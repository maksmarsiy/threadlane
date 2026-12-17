"""Заполнение пустой демобазы и обновление ключей существующих профилей."""

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.keys import DEMO_USERS, LEGACY_DEMO_KEYS, key_digest
from app.db.models import Follow, Like, Tweet, User, bootstrap_state
from app.db.session import create_database_engine, create_session_factory


def add_demo_data(session: Session) -> None:
    """Добавить профили, подписки и публикации с разным числом лайков."""
    diana, maksim, oksana = (
        User(name=name, api_key_hash=key_digest(key)) for name, key in DEMO_USERS
    )
    session.add_all(
        [
            Follow(follower=diana, following=maksim),
            Follow(follower=diana, following=oksana),
            Follow(follower=maksim, following=diana),
            Follow(follower=oksana, following=maksim),
        ]
    )
    posts = [
        (diana, "Собрала вопросы к сегодняшней встрече. Добавьте свои до обеда."),
        (maksim, "Проверил сценарий первого запуска с чистой базой."),
        (oksana, "Выложила заметки с демонстрации в общую папку."),
        (maksim, "Нашёл пример для раздела о пагинации."),
        (oksana, "На следующей встрече покажу черновик материалов."),
        (maksim, "Добавил в план отдельную проверку восстановления данных."),
        (oksana, "Спасибо за комментарии к вчерашней демонстрации."),
        (maksim, "Собрал список повторяющихся вопросов команды."),
        (oksana, "Уточнила расписание тестовых запусков."),
        (maksim, "Освободилось время для парной проверки во второй половине дня."),
        (oksana, "Завтра начнём с результатов проверки сборки."),
        (maksim, "Подготовил небольшой набор данных для показа ленты."),
    ]
    tweets = [Tweet(author=author, content=content) for author, content in posts]
    session.add_all(tweets)
    session.add_all(
        [
            Like(tweet=tweets[1], user=diana),
            Like(tweet=tweets[1], user=oksana),
            Like(tweet=tweets[2], user=maksim),
        ]
    )


def initialize_demo(settings: Settings, sessions: sessionmaker[Session]) -> bool:
    """Заполнить пустую базу один раз или обновить отпечатки прежних ключей."""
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
            session.scalar(claim) is not None
            and session.scalar(select(User.id).limit(1)) is None
        ):
            add_demo_data(session)
            return True

        for old_key, new_key in LEGACY_DEMO_KEYS.items():
            new_digest = key_digest(new_key)
            new_key_is_taken = (
                select(User.id).where(User.api_key_hash == new_digest).exists()
            )
            session.execute(
                update(User)
                .where(User.api_key_hash == key_digest(old_key), ~new_key_is_taken)
                .values(api_key_hash=new_digest)
            )
        return False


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
