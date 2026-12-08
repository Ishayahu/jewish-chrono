"""Publish operational budget only. Requires google-api-python-client and google-auth.
Run after the dashboard publisher; reuse its frozen goal from GitHub.
Pass --credentials PATH to a service-account JSON outside the repo,
or set GOOGLE_APPLICATION_CREDENTIALS.
Share the spreadsheet with that service account as editor.
"""
import argparse
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import google.auth
from google.oauth2 import service_account
from googleapiclient.discovery import build
from decimal import Decimal
from publish_from_calc import Workbook, cycles_from_book, remote_previous, github_token, existing_password, SOURCE_CELLS

SHEET_ID = "1nQNEresKTI0b5LzVhmZQhT0AFLmqWhKNlz369CIoCPU"

# Keep the encrypted dashboard publisher unchanged; extend its cached-cell
# reader only in this process, before opening the workbook.
BUSINESS_REFS = tuple(f"J{row}" for row in range(19, 29))
SOURCE_CELLS["Мои"] = tuple(dict.fromkeys(
    (*SOURCE_CELLS["Мои"], "C3", "C56", "C16", *BUSINESS_REFS)
))

def liquidity_rows(book):
    def num(ref):
        return book.source_num("Мои", ref)
    categories = [num(ref) for ref in BUSINESS_REFS]
    business = num("C16")
    if abs(sum(categories, Decimal("0")) - business) > Decimal("0.05"):
        raise RuntimeError("Business card C16 does not reconcile with J19:J28")
    gap = sum((-v for v in categories if v < 0), Decimal("0"))
    def debt(ref):
        value = book.source_num("Сводка", ref)
        if value > 0:
            raise RuntimeError(f"Expected non-positive debt in Сводка!{ref}")
        return float(-value)
    return [
        ["Время сохранения Calc (МСК)", datetime.fromtimestamp(book.path.stat().st_mtime, ZoneInfo("Europe/Moscow")).isoformat()],
        ["Т-Банк, карта, RUB", float(num("C3"))],
        ["Сбербанк, карта, RUB", float(num("C56"))],
        ["Бизнес-карта, RUB", float(business)],
        ["Дефицит обеспечения бизнес-карты, RUB", float(gap)],
        ["Копилка Т-Банк, RUB", float(num("C50"))],
        ["Копилка Сбербанк, RUB", float(num("C57"))],
        ["Семейный дефицит, RUB", float(max(Decimal("0"), num("C68")))],
        ["ГМАХ МЕОЦ, USD", debt("I23")],
        ["Цдока МЕОЦ, RUB", debt("I14")],
        ["Мама, RUB", debt("I17")],
        ["Бюджет МЕОЦ, RUB", debt("I9")],
        ["Свой ГМАХ, RUB", float(max(Decimal("0"), book.source_num("ГМАХ мой", "C5")))],
    ]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--book", type=Path, default=Path.home()/"OneDrive"/"Documents"/"Бюджет_2.ods")
    p.add_argument('--credentials', type=Path, help='Path to service-account JSON')
    p.add_argument('--non-interactive', action='store_true', help='Do not prompt for GitHub credentials or dashboard password')
    a = p.parse_args()
    today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
    book = Workbook(a.book)
    cycle = cycles_from_book(book, datetime.fromisoformat(today).date())[0]
    _, report = remote_previous(github_token(non_interactive=a.non_interactive), existing_password("FINANCE_OWNER_PASSWORD", "Dashboard password", non_interactive=a.non_interactive))
    goal = report.get("dailyGoal", {})
    if goal.get("date") != today or not isinstance(goal.get("target"), (int,float)):
        raise RuntimeError("Publish today's dashboard first; no current frozen goal")
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    if a.credentials:
        credentials = service_account.Credentials.from_service_account_file(str(a.credentials.expanduser()), scopes=scopes)
    else:
        credentials, _ = google.auth.default(scopes=scopes)
    api = build("sheets", "v4", credentials=credentials).spreadsheets()
    current = api.values().get(spreadsheetId=SHEET_ID, range="'Показатели'!B2").execute().get("values", [])
    already_published = bool(current and current[0] and current[0][0] == today)
    if already_published:
        existing = api.values().get(spreadsheetId=SHEET_ID, range="'Показатели'!B7").execute().get("values", [])
        if existing and existing[0] and existing[0][0]:
            print("Already published today; preserving operations and opening balances")
            return
    budgets = cycle["budgets"]
    if not budgets or len(budgets)>999:
        raise RuntimeError("Invalid category count")
    def cell(v):
        return {"userEnteredValue": {"numberValue":v} if isinstance(v,(int,float)) else {"stringValue":v}}
    def write(sheet, row, col, data, endrow, endcol):
        return {"updateCells":{"range":{"sheetId":sheet,"startRowIndex":row,"endRowIndex":endrow,"startColumnIndex":col,"endColumnIndex":endcol},"rows":[{"values":[cell(v) for v in line]} for line in data],"fields":"userEnteredValue"}}
    liquidity = write(190000001,6,0,liquidity_rows(book),19,2)
    if already_published:
        api.batchUpdate(spreadsheetId=SHEET_ID,body={"requests":[liquidity]}).execute()
        print("Liquidity snapshot added; existing goal and operations preserved:", today)
        return
    requests = [
        liquidity,
        write(190000001,1,1,[[today],[goal["target"]]],3,2),
        write(190000002,1,0,[[b["name"],b["limit"],b["remaining"]] for b in budgets],1000,3),
        write(190000003,1,0,[],1000,8),
    ]
    api.batchUpdate(spreadsheetId=SHEET_ID,body={"requests":requests}).execute()
    print("Daily operational snapshot published:", today)

if __name__ == "__main__":
    main()
