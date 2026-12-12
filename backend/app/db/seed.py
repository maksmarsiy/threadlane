"""Однократное заполнение пустой демонстрационной базы."""

from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import Follow, Like, Tweet, User, bootstrap_state
from app.db.session import create_database_engine, create_session_factory


def add_demo_data(session: Session) -> None:
    """Добавить профили, подписки и публикации с разным числом лайков."""
    anna, mikhail, olga = (
        User(name=name, api_key_hash=sha256(key.encode()).hexdigest())
        for name, key in [
            ("Анна", "test"),
            ("Михаил", "demo-mikhail"),
            ("Ольга", "demo-olga"),
        ]
    )
    session.add_all(
        [
            Follow(follower=anna, following=mikhail),
            Follow(follower=anna, following=olga),
            Follow(follower=mikhail, following=anna),
            Follow(follower=olga, following=mikhail),
        ]
    )
    posts = [
        (anna, "Собрала вопросы к сегодняшней встрече. Добавьте свои до обеда."),
        (mikhail, "Проверил сценарий первого запуска с чистой базой."),
        (olga, "Выложила заметки с демонстрации в общую папку."),
        (mikhail, "Нашёл пример для раздела о пагинации."),
        (olga, "На следующей встрече покажу черновик материалов."),
        (mikhail, "Добавил в план отдельную проверку восстановления данных."),
        (olga, "Спасибо за комментарии к вчерашней демонстрации."),
        (mikhail, "Собрал список повторяющихся вопросов команды."),
        (olga, "Уточнила расписание тестовых запусков."),
        (mikhail, "Освободилось время для парной проверки во второй половине дня."),
        (olga, "Завтра начнём с результатов проверки сборки."),
        (mikhail, "Подготовил небольшой набор данных для показа ленты."),
    ]
    tweets = [Tweet(author=author, content=content) for author, content in posts]
    session.add_all(tweets)
    session.add_all(
        [
            Like(tweet=tweets[1], user=anna),
            Like(tweet=tweets[1], user=olga),
            Like(tweet=tweets[2], user=mikhail),
        ]
    )


def initialize_demo(settings: Settings, sessions: sessionmaker[Session]) -> bool:
    """Записать служебную отметку и данные в одной транзакции."""
    if settings.threadlane_mode != "demo":
        return False

    with sessions.begin() as session:
        # Уникальный ключ сериализует параллельные запуски на одной базе.
        claim = (
            insert(bootstrap_state)
            .values(name="demo")
            .on_conflict_do_nothing(index_elements=[bootstrap_state.c.name])
            .returning(bootstrap_state.c.name)
        )
        if (
            session.scalar(claim) is None
            or session.scalar(select(User.id).limit(1)) is not None
        ):
            return False
        add_demo_data(session)
        return True


def main() -> None:
    """Запустить инициализацию на этапе старта сервера."""
    settings = Settings()
    engine = create_database_engine(settings)
    try:
        initialize_demo(settings, create_session_factory(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
