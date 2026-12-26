import config


def build_repository():
    if config.DATABASE_URL:
        from .postgres import PostgresRepository

        return PostgresRepository(config.DATABASE_URL)
    from .sqlite import SQLiteRepository

    return SQLiteRepository()
