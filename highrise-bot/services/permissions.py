"""
Permissions — 4-tier role-based permission system

Roles (highest to lowest):
  owner (4) > admin (3) > vip (2) > user (1)
"""

from config.settings import get_permissions, save_permissions
from utils.logger import Logger

log = Logger("Permissions")

# Role hierarchy — higher number = more power
ROLE_LEVELS = {
    "owner": 4,
    "admin": 3,
    "vip": 2,
    "user": 1,
}

ROLE_NAMES = list(ROLE_LEVELS.keys())

# Temporary roles granted during the session (e.g. via tipping)
_temp_roles: dict[str, str] = {}


def get_user_role(user_id: str) -> str:
    """Get the role of a user by their Highrise user ID."""
    # Check temp role first
    if user_id in _temp_roles:
        return _temp_roles[user_id]

    perms = get_permissions()
    roles = perms.get("roles", {})

    # Check from highest to lowest
    for role in ["owner", "admin", "vip"]:
        if user_id in roles.get(role, []):
            return role

    return perms.get("default_role", "user")


def get_role_level(role: str) -> int:
    """Get the numeric level of a role."""
    return ROLE_LEVELS.get(role.lower(), 1)


def grant_temp_role(user_id: str, role: str):
    """Grant a temporary role to a user for this session (not saved to disk)."""
    if role.lower() in ROLE_LEVELS:
        _temp_roles[user_id] = role.lower()
        log.success(f"Granted temporary role {role} to {user_id}")


def has_permission(user_id: str, command: str) -> bool:
    """Check if a user has permission to use a command."""
    perms = get_permissions()
    user_role = get_user_role(user_id)
    user_level = get_role_level(user_role)

    # Get required role for the command
    cmd_perms = perms.get("command_permissions", {})
    required_role = cmd_perms.get(command, "user")
    required_level = get_role_level(required_role)

    return user_level >= required_level


def has_role(user_id: str, required_role: str) -> bool:
    """Check if a user has a specific role or higher."""
    user_role = get_user_role(user_id)
    user_level = get_role_level(user_role)
    required_level = get_role_level(required_role)
    return user_level >= required_level


def get_command_required_role(command: str) -> str:
    """Get the minimum required role for a command."""
    perms = get_permissions()
    cmd_perms = perms.get("command_permissions", {})
    return cmd_perms.get(command, "user")


def promote_user(user_id: str, target_role: str, promoter_id: str) -> tuple[bool, str]:
    """
    Promote a user to a new role.
    Returns (success, message).
    """
    target_role = target_role.lower()
    if target_role not in ROLE_LEVELS:
        return False, f"Invalid role: {target_role}. Valid roles: {', '.join(ROLE_NAMES)}"

    if target_role == "owner":
        return False, "Cannot promote to owner — owner is set via .env"

    promoter_role = get_user_role(promoter_id)
    promoter_level = get_role_level(promoter_role)
    target_level = get_role_level(target_role)

    # Promoter must be higher level than the target role
    if promoter_level <= target_level:
        return False, f"You cannot promote someone to {target_role} — you need a higher role"

    # Check the user's current role
    current_role = get_user_role(user_id)
    if get_role_level(current_role) >= target_level:
        return False, f"User is already {current_role} (same or higher than {target_role})"

    perms = get_permissions()

    # Remove from all lower role lists
    for role_name in ["admin", "vip", "user"]:
        role_list = perms["roles"].get(role_name, [])
        if user_id in role_list:
            role_list.remove(user_id)

    # Add to new role list
    if user_id not in perms["roles"].get(target_role, []):
        perms["roles"].setdefault(target_role, []).append(user_id)

    save_permissions()
    log.success(f"Promoted user {user_id} to {target_role} (by {promoter_id})")
    return True, f"✅ User promoted to {target_role}"


def demote_user(user_id: str, demoter_id: str) -> tuple[bool, str]:
    """
    Demote a user by one level.
    Returns (success, message).
    """
    current_role = get_user_role(user_id)
    current_level = get_role_level(current_role)
    demoter_level = get_role_level(get_user_role(demoter_id))

    if current_role == "owner":
        return False, "Cannot demote the owner"

    if current_role == "user":
        return False, "User is already at the lowest role"

    if demoter_level <= current_level:
        return False, f"You cannot demote a {current_role} — you need a higher role"

    perms = get_permissions()

    # Remove from current role
    role_list = perms["roles"].get(current_role, [])
    if user_id in role_list:
        role_list.remove(user_id)

    # Determine new role (one level down)
    role_order = ["user", "vip", "admin", "owner"]
    current_idx = role_order.index(current_role)
    new_role = role_order[max(0, current_idx - 1)]

    # Add to new role (unless it's the default "user")
    if new_role != "user":
        perms["roles"].setdefault(new_role, []).append(user_id)

    save_permissions()
    log.success(f"Demoted user {user_id} from {current_role} to {new_role} (by {demoter_id})")
    return True, f"✅ User demoted from {current_role} to {new_role}"


def get_role_display(role: str) -> str:
    """Get a display-friendly role name with emoji."""
    icons = {
        "owner": "👑 Owner",
        "admin": "🛡️ Admin",
        "vip": "⭐ VIP",
        "user": "👤 User",
    }
    return icons.get(role.lower(), f"👤 {role}")
