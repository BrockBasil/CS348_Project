#!/usr/bin/env python3
"""
Creates the portfolio database and starting cryptocurrency choices.
"""

# Python library imports
import sqlite3
from pathlib import Path


def setup_database():
	"""Runs schema.sql without clearing existing holdings."""
	# Finds files in the project folder.
	projectPath = Path(__file__).resolve().parent
	schemaPath = projectPath / "schema.sql"
	databasePath = projectPath / "portfolio.db"
	schemaSql = schemaPath.read_text(encoding="utf-8")
	connection = sqlite3.connect(databasePath)

	try:
		# schema.sql starts and commits the setup transaction.
		connection.executescript(schemaSql)
	except sqlite3.Error:
		connection.rollback()
		raise
	finally:
		connection.close()

	print("Database ready: {}".format(databasePath))


if __name__ == "__main__":
	setup_database()
