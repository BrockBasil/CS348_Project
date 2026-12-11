#!/usr/bin/env python3
"""
Cryptocurrency portfolio tracker using Flask and SQLite.
Displays holdings and records purchases and sales.
"""

# Flask library imports
from flask import Flask, render_template, request, redirect, url_for, abort

# Python library imports
import sqlite3
import secrets
from pathlib import Path
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_UP


app = Flask(__name__)
MAX_DATABASE_INTEGER = 9223372036854775807

# Protects the local trade forms without browser sessions.
FORM_TOKEN = secrets.token_hex(32)


@app.errorhandler(400)
def show_input_error(error):
	"""Returns invalid inputs to the main page with a short message."""
	return redirect(url_for("show_home", error=error.description), code=303)

@app.errorhandler(sqlite3.OperationalError)
def show_database_error(error):
	"""Returns database lock errors to the main page."""
	if error.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
		return redirect(url_for("show_home", error="The database is busy. Please try again."), code=303)
	raise error

def get_database_connection():
	"""Opens the existing database and enables foreign keys."""
	projectPath = Path(__file__).resolve().parent
	databasePath = projectPath / "portfolio.db"
	if not databasePath.is_file():
		abort(503, description="Run python3 setup_database.py first.")

	connection = sqlite3.connect(databasePath)
	connection.row_factory = sqlite3.Row
	connection.execute("PRAGMA foreign_keys = ON")
	return connection


def get_default_portfolio(connection):
	"""Finds My Portfolio without assuming its ID is 1."""
	portfolio = connection.execute("""
		SELECT portfolio_id, name
		FROM portfolio
		WHERE name = ?
	""", ("My Portfolio",)).fetchone()
	if portfolio is None:
		abort(503, description="Run python3 setup_database.py first.")
	return portfolio


def parse_positive_units(value, decimalPlaces, fieldName):
	"""Checks an input and converts it to the integer units stored in SQLite."""
	if len(value) > 64:
		abort(400, description="{} is too long.".format(fieldName))
	try:
		number = Decimal(value)
	except InvalidOperation:
		abort(400, description="Enter a valid {}.".format(fieldName.lower()))
	if not number.is_finite() or number <= 0:
		abort(400, description="{} must be greater than zero.".format(fieldName))

	with localcontext() as settings:
		settings.prec = 50
		scale = Decimal(10 ** decimalPlaces)
		if number > Decimal(MAX_DATABASE_INTEGER) / scale:
			abort(400, description="{} is too large.".format(fieldName))
		units = number * scale
		# Allows extra trailing zeros, but not extra fractional digits.
		if units != units.to_integral_value():
			abort(400, description="{} allows up to {} decimal places.".format(fieldName, decimalPlaces))
		return int(units)


def get_holdings(connection, portfolioId, cryptoId, minimumCost):
	"""Retrieves matching holdings and their total purchase cost for display."""
	query = """
		SELECT crypto.name, crypto.symbol,
			holding.amount, holding.average_purchase_price
		FROM holding
		JOIN crypto
		ON holding.crypto_id = crypto.crypto_id
		WHERE holding.portfolio_id = ?
	"""
	parameters = [portfolioId]
	if cryptoId:
		query += " AND holding.crypto_id = ?"
		parameters.append(cryptoId)
	query += " ORDER BY crypto.name ASC"
	rows = connection.execute(query, parameters).fetchall()
	holdings = []
	totalPurchaseCost = Decimal("0")

	# Converts millionths of coins and thousandths of dollars for display.
	with localcontext() as settings:
		settings.prec = 50
		settings.rounding = ROUND_HALF_UP
		for row in rows:
			amount = Decimal(row["amount"]) / Decimal(1000000)
			price = Decimal(row["average_purchase_price"]) / Decimal(1000)
			purchaseCost = amount * price
			if purchaseCost < minimumCost:
				continue
			# Adds only holdings that pass both report filters.
			totalPurchaseCost += purchaseCost
			holdings.append({
				"name": row["name"], "symbol": row["symbol"],
				"amount": "{:.6f}".format(amount),
				"average_purchase_price": "{:,.3f}".format(price),
				"purchase_cost": "{:,.2f}".format(purchaseCost)
			})
		formattedTotal = "{:,.2f}".format(totalPurchaseCost)
	return holdings, formattedTotal


def record_purchase(connection, portfolioId, cryptoId, amountUnits, priceUnits):
	"""Inserts a holding or updates its amount and weighted average price."""
	try:
		# Keeps reading and updating a holding together as one transaction.
		connection.execute("BEGIN IMMEDIATE")
		holding = connection.execute("""
			SELECT amount, average_purchase_price
			FROM holding
			WHERE portfolio_id = ?
			AND crypto_id = ?
		""", (portfolioId, cryptoId)).fetchone()

		if holding is None:
			connection.execute("""
				INSERT INTO holding (portfolio_id, crypto_id, amount, average_purchase_price)
				VALUES (?, ?, ?, ?)
			""", (portfolioId, cryptoId, amountUnits, priceUnits))
		else:
			newAmount = holding["amount"] + amountUnits
			if newAmount > MAX_DATABASE_INTEGER:
				raise ValueError

			# Weights each price by its quantity, using stored units.
			weightedTotal = (holding["amount"] * holding["average_purchase_price"]
				+ amountUnits * priceUnits)
			with localcontext() as settings:
				settings.prec = 50
				averagePrice = Decimal(weightedTotal) / Decimal(newAmount)
				newPrice = int(averagePrice.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

			connection.execute("""
				UPDATE holding
				SET amount = ?, average_purchase_price = ?
				WHERE portfolio_id = ?
				AND crypto_id = ?
			""", (newAmount, newPrice, portfolioId, cryptoId))
		connection.commit()
	except (sqlite3.Error, ValueError):
		connection.rollback()
		raise


def record_sale(connection, portfolioId, cryptoId, amountUnits):
	"""Updates a partial holding or sells all when the requested amount meets or exceeds it."""
	try:
		connection.execute("BEGIN IMMEDIATE")
		holding = connection.execute("""
			SELECT amount
			FROM holding
			WHERE portfolio_id = ?
			AND crypto_id = ?
		""", (portfolioId, cryptoId)).fetchone()
		if holding is None:
			raise ValueError

		if amountUnits >= holding["amount"]:
			connection.execute("""
				DELETE FROM holding
				WHERE portfolio_id = ?
				AND crypto_id = ?
			""", (portfolioId, cryptoId))
		else:
			# A partial sale changes the quantity, not its average purchase price.
			connection.execute("""
				UPDATE holding
				SET amount = ?
				WHERE portfolio_id = ?
				AND crypto_id = ?
			""", (holding["amount"] - amountUnits, portfolioId, cryptoId))
		connection.commit()
	except (sqlite3.Error, ValueError):
		connection.rollback()
		raise


@app.route("/")
def show_home():
	"""Displays database choices and holdings matching the report filters."""
	minimumCostInput = request.args.get("minimum_cost", "").strip()
	try:
		if len(minimumCostInput) > 64:
			raise ValueError
		minimumCost = Decimal(minimumCostInput) if minimumCostInput else Decimal("0")
		if not minimumCost.is_finite() or minimumCost < 0:
			raise ValueError
		if minimumCost.as_tuple().exponent < -2:
			raise ValueError
	except (ValueError, InvalidOperation):
		abort(400, description="Enter a minimum purchase cost of zero or more, with up to 2 decimal places.")

	connection = get_database_connection()
	try:
		cryptoChoices = connection.execute("""
			SELECT crypto_id, name, symbol
			FROM crypto
			ORDER BY name ASC
		""").fetchall()
		selectedCryptoId = request.args.get("crypto_id", "")
		validIds = [str(crypto["crypto_id"]) for crypto in cryptoChoices]
		if selectedCryptoId and selectedCryptoId not in validIds:
			abort(400, description="Invalid cryptocurrency selection.")

		portfolio = get_default_portfolio(connection)
		# Lists all owned assets for selling, regardless of the display filter.
		sellChoices = connection.execute("""
			SELECT crypto.crypto_id, crypto.name, crypto.symbol
			FROM holding
			JOIN crypto
			ON holding.crypto_id = crypto.crypto_id
			WHERE holding.portfolio_id = ?
			ORDER BY crypto.name ASC
		""", (portfolio["portfolio_id"],)).fetchall()
		holdings, totalPurchaseCost = get_holdings(connection, portfolio["portfolio_id"], selectedCryptoId, minimumCost)
	finally:
		connection.close()

	return render_template("home.html", cryptoChoices=cryptoChoices,
		holdings=holdings, totalPurchaseCost=totalPurchaseCost,
		selectedCryptoId=selectedCryptoId, formToken=FORM_TOKEN,
		sellChoices=sellChoices, minimumCostInput=minimumCostInput,
		errorMessage=request.args.get("error", ""))


@app.route("/buy", methods=["POST"])
def buy_crypto():
	"""Reads the Buy form, records the purchase, and returns to the holdings."""
	if not secrets.compare_digest(request.form.get("form_token", "").encode(), FORM_TOKEN.encode()):
		abort(400, description="Refresh the page and submit the form again.")

	amountUnits = parse_positive_units(request.form.get("amount", ""), 6, "Purchase amount")
	priceUnits = parse_positive_units(request.form.get("purchase_price", ""), 3, "Purchase price")

	cryptoId = request.form.get("buy_crypto_id", "")
	connection = get_database_connection()
	try:
		crypto = connection.execute("SELECT crypto_id FROM crypto WHERE crypto_id = ?", (cryptoId,)).fetchone()
		if crypto is None:
			abort(400, description="Select a cryptocurrency.")
		portfolio = get_default_portfolio(connection)
		record_purchase(connection, portfolio["portfolio_id"], crypto["crypto_id"], amountUnits, priceUnits)
	except ValueError:
		abort(400, description="The combined quantity exceeds the storage limit.")
	finally:
		connection.close()

	# Redirecting to a GET prevents refresh from repeating the purchase.
	return redirect(url_for("show_home"), code=303)


@app.route("/sell", methods=["POST"])
def sell_crypto():
	"""Reads the Sell form and records a partial or full sale."""
	if not secrets.compare_digest(request.form.get("form_token", "").encode(), FORM_TOKEN.encode()):
		abort(400, description="Refresh the page and submit the form again.")
	amountUnits = parse_positive_units(request.form.get("sell_amount", ""), 6, "Sale amount")

	cryptoId = request.form.get("sell_crypto_id", "")
	connection = get_database_connection()
	try:
		portfolio = get_default_portfolio(connection)
		record_sale(connection, portfolio["portfolio_id"], cryptoId, amountUnits)
	except ValueError:
		abort(400, description="Select an owned cryptocurrency.")
	finally:
		connection.close()
	return redirect(url_for("show_home"), code=303)


if __name__ == "__main__":
	app.run(host="127.0.0.1", port=5001)
