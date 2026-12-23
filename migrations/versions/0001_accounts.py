"""baseline plus accounts: additive only, safe on existing databases"""
from alembic import op
from main import migrate
revision, down_revision = "0001", None
def upgrade(): migrate(op.get_bind())
