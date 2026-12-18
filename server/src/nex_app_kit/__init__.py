"""nex-app-kit — the server of the ICC app template (DEV-250, DEV-252). See ``kit.py`` for how an app mounts it."""

from . import constraints
from .background import BackgroundWork, BackgroundWorkState
from .conversations import conversation_routes
from .errors import KitError, request_language
from .i18n import load_server_messages, tr
from .kit import ADMIN_USERNAME, AgentChanged, AgentChoice, AppKit
from .layout import SIDEBAR_WIDTH, Limit
from .manager import Identity, ManagerLink, ManagerLinkError, ManagerUnavailable
from .manifest import AgentRole, Manifest, ManifestError, load_manifest, manifest_from_data
from .migrate import upgrade_database
from .models import KitBase, User
from .passwords import PASSWORD_MIN_LENGTH
from .sessions import AccountChanged, AccountEvent
from .system_settings import KIT_SETTINGS, SettingChanged, SettingDefinition, SystemSettings

# DEV-785 — every engine of an app on the kit reports a broken constraint as IntegrityError, on pg8000 too.
constraints.install()

__all__ = [
    "ADMIN_USERNAME",
    "KIT_SETTINGS",
    "PASSWORD_MIN_LENGTH",
    "SIDEBAR_WIDTH",
    "AccountChanged",
    "AccountEvent",
    "AgentChanged",
    "AgentChoice",
    "AgentRole",
    "AppKit",
    "BackgroundWork",
    "BackgroundWorkState",
    "Identity",
    "KitBase",
    "KitError",
    "Limit",
    "ManagerLink",
    "ManagerLinkError",
    "ManagerUnavailable",
    "Manifest",
    "ManifestError",
    "SettingChanged",
    "SettingDefinition",
    "SystemSettings",
    "User",
    "conversation_routes",
    "load_manifest",
    "load_server_messages",
    "manifest_from_data",
    "request_language",
    "tr",
    "upgrade_database",
]
