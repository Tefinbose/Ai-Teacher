import pymysql

# Use PyMySQL as the MySQLdb driver so TiDB Cloud TLS works reliably on Windows.
pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()
