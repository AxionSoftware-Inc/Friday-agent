"""Optional PostgreSQL repository boundary.

The application can adopt this adapter when DATABASE_URL and psycopg are provided;
local development deliberately keeps SQLite as the zero-setup default.
"""


class PostgresRepository:
    name = 'postgres'

    def __init__(self, dsn: str):
        self.dsn = dsn

    def _connect(self):
        try:
            import psycopg
        except ImportError as error:
            raise RuntimeError('PostgreSQL uchun psycopg[binary] o‘rnating') from error
        return psycopg.connect(self.dsn)

    def initialize(self) -> None:
        # Schema migration is intentionally kept explicit before production cutover.
        with self._connect() as connection:
            connection.execute('SELECT 1')

    def health(self) -> bool:
        with self._connect() as connection:
            connection.execute('SELECT 1')
        return True
