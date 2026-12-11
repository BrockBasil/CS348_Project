-- Creates tables and starting choices without clearing holdings.
PRAGMA foreign_keys = ON;

BEGIN IMMEDIATE;

-- Stores the cryptocurrencies available in the application.
CREATE TABLE IF NOT EXISTS crypto (
	crypto_id INTEGER PRIMARY KEY,
	name TEXT NOT NULL CHECK (length(trim(name)) > 0),
	symbol TEXT NOT NULL UNIQUE CHECK (length(trim(symbol)) > 0)
);

-- Stores portfolios.
CREATE TABLE IF NOT EXISTS portfolio (
	portfolio_id INTEGER PRIMARY KEY,
	name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0)
);

-- Stores one holding per cryptocurrency in each portfolio.
CREATE TABLE IF NOT EXISTS holding (
	holding_id INTEGER PRIMARY KEY,
	portfolio_id INTEGER NOT NULL,
	crypto_id INTEGER NOT NULL,

	-- Stores millionths of a coin: 0.000130 coins is stored as 130.
	amount INTEGER NOT NULL
		CHECK (typeof(amount) = 'integer' AND amount > 0),

	-- Stores thousandths of a dollar: $1.233 is stored as 1233.
	average_purchase_price INTEGER NOT NULL
		CHECK (typeof(average_purchase_price) = 'integer'
			   AND average_purchase_price > 0),

	FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id),
	FOREIGN KEY (crypto_id) REFERENCES crypto(crypto_id),
	UNIQUE (portfolio_id, crypto_id)
);

-- Adds the default portfolio only if it does not already exist.
INSERT INTO portfolio (name)
SELECT 'My Portfolio'
WHERE NOT EXISTS (
	SELECT portfolio_id
	FROM portfolio
	WHERE name = 'My Portfolio'
);

-- Adds cryptocurrency choices only if they are missing.
INSERT INTO crypto (name, symbol)
SELECT 'Bitcoin', 'BTC'
WHERE NOT EXISTS (
	SELECT crypto_id
	FROM crypto
	WHERE symbol = 'BTC'
);

INSERT INTO crypto (name, symbol)
SELECT 'Ethereum', 'ETH'
WHERE NOT EXISTS (
	SELECT crypto_id
	FROM crypto
	WHERE symbol = 'ETH'
);

INSERT INTO crypto (name, symbol)
SELECT 'Solana', 'SOL'
WHERE NOT EXISTS (
	SELECT crypto_id
	FROM crypto
	WHERE symbol = 'SOL'
);

INSERT INTO crypto (name, symbol)
SELECT 'Cardano', 'ADA'
WHERE NOT EXISTS (
	SELECT crypto_id
	FROM crypto
	WHERE symbol = 'ADA'
);

INSERT INTO crypto (name, symbol)
SELECT 'Dogecoin', 'DOGE'
WHERE NOT EXISTS (
	SELECT crypto_id
	FROM crypto
	WHERE symbol = 'DOGE'
);

-- Supports alphabetical cryptocurrency dropdowns.
CREATE INDEX IF NOT EXISTS crypto_name_index
ON crypto (name);

COMMIT;
