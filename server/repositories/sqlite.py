import db


class SQLiteRepository:
    name = 'sqlite'

    def initialize(self) -> None:
        db.initialize()

    def health(self) -> bool:
        with db.db() as connection:
            connection.execute('SELECT 1').fetchone()
        return True
