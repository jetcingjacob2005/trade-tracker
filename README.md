# Commodity Trade Tracker

## Run
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://127.0.0.1:8000 (API docs: /docs)

## Test
    python -m unittest

## Features
Trade add/edit/delete, net position, profit/loss against market price, position limit warning.

## Design
`commodities` (1) to (many) `trades`. FastAPI + SQLite + plain JavaScript.
Profit/loss: BUY = (market - price) x qty; SELL = (price - market) x qty.

## Limits
Price history is simulated, market prices are entered by hand, and there is no login.

## Risk analytics
FIFO realised/unrealised P&L, historical VaR and Expected Shortfall (250 days), rolling 100-day VaR backtest with the Kupiec test.

## AI assistant (second terminal)
    python -m uvicorn ai_service:app --port 8001
Without an LLM key it returns the matching notes (retrieval only).

## Docker (runs both services)
    docker compose up --build
