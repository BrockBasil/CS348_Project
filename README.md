# Crypto Portfolio Tracker

A local web application for recording cryptocurrency purchases and sales and
viewing holdings and their purchase cost.

## Installation

From the project folder, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Database Setup

```bash
python3 setup_database.py
```

This creates the database, a default portfolio, and five cryptocurrency choices.
Existing holdings are preserved if setup is run again.

## Run

```bash
source .venv/bin/activate
python3 app.py
```

Open [http://127.0.0.1:5001/](http://127.0.0.1:5001/) in your browser. Press Control+C in Terminal to stop.

## Usage

Under **Record a Purchase**, choose a cryptocurrency, enter the amount purchased
and USD price per coin, then click **Record Purchase**. A new asset creates a
holding; an additional purchase updates its amount and weighted average price.
Amounts allow six decimal places and prices three. Extra trailing zeros are
allowed. Use numbers without dollar signs or commas.

Under **Record a Sale**, choose a holding, enter the quantity to sell, and click
**Record Sale**. A partial sale reduces its amount without changing the average
purchase price. Entering the full quantity or a larger amount sells all of that
holding and removes it. The Sell dropdown contains only assets you own.

Under **View Holdings**, select a cryptocurrency and/or enter a **Minimum Purchase
Cost (USD)**, then click **Show Holdings**. Only holdings at or above the entered
cost are shown. Choose **All cryptocurrencies** and leave the minimum blank to
view the full portfolio.

The table displays the amount owned, average purchase price, and purchase cost.
Purchase cost refers to the quantity currently held, not current market value.
The total below the table includes only the displayed holdings and is $0.00 if
none match. Purchases and sales return to the full portfolio; reapply any filters
to view the updated filtered report.

Trades are recorded locally; the application does not place orders or retrieve
live prices. Input errors appear below the page title. If the server restarts
while a form is open, refresh before submitting.

## AI usage

AI Usage

I used ChatGPT to help with the Flask implementation, adjust SQL queries,
and troubleshoot errors. I also asked it to review the entire project for
consistency in syntax, naming, and formatting.

ChatGPT helped me deploy the tracker on AWS Lightsail and set up HTTPS
and automatic certificate renewal. To verify the database error handling,
I kept a transaction open and tried to record a purchase through the site.
I confirmed that the app stayed on the main page and asked me to try again.
