"""Правила управления подписками текущего пользователя."""

from sqlalchemy.orm import Session

from app.core.errors import SelfFollow
from app.queries.follows import add_follow, remove_follow
from app.services.users import require_user


def set_following(
    session: Session, follower_id: int, target_id: int, *, following: bool
) -> None:
    """Привести подписку на другого пользователя к запрошенному состоянию."""
    if follower_id == target_id:
        raise SelfFollow
    require_user(session, target_id)
    if following:
        add_follow(session, follower_id, target_id)
    else:
        remove_follow(session, follower_id, target_id)
    session.commit()
