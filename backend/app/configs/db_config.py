import mysql.connector
from app.configs.config import Config

class DBConfig:
    def __init__(self):
        self.config = Config()
        port = self.config.MYSQL_DB_PORT
        if isinstance(port, str) and port.isdigit():
            port = int(port)
        self.db = mysql.connector.connect(
            host=self.config.MYSQL_DB_URL,
            port=port or 3306,
            user=self.config.MYSQL_DB_USER,
            password=self.config.MYSQL_DB_PASSWORD,
            database=self.config.MYSQL_DB_NAME
        )
    def get_db(self):
        return self.db