# Smart Metro Prototype
A Flask + SQLite academic prototype implementing station management, passenger-count entry,
validation, analytics, CSV export and Random Forest passenger-load forecasting.

## Run on Windows
1. Install Python 3.10+.
2. Extract this ZIP and open the folder in VS Code.
3. In Terminal run:
   `python -m venv venv`
   `venv\Scripts\activate`
   `pip install -r requirements.txt`
   `python app.py`
4. Open http://127.0.0.1:5000

Demo login: **admin** / **admin123**

The database `metro.db` is created automatically and seeded with 16 example stations and
15 days of synthetic passenger counts. These are simulated values, NOT official Pune Metro
or live passenger data. Delete metro.db to reset/reseed.

The Random Forest model groups records into hourly totals, uses hour, weekday and three
previous observations as features, performs a chronological holdout evaluation with MAE,
then forecasts the next six hours. Forecasts are experimental decision-support estimates,
not certified crowd-safety alerts.

For real deployment, replace the demo login, set a strong SECRET_KEY, disable debug mode,
and implement proper authentication and access controls. This prototype does not connect
to CCTV, ticketing, train control, live sensors or official metro APIs.
