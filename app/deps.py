from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Group, GroupMember, User


def get_group_for_member(db: Session, group_id: int, user: User) -> Group:
    group = db.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    is_member = (
        db.query(GroupMember).filter_by(group_id=group_id, user_id=user.id).first() is not None
    )
    if not is_member:
        raise HTTPException(status_code=404, detail="Group not found")
    return group
