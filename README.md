# 💰 給与計算システム

勤怠の記録から給与計算、給与明細の発行、有給休暇の管理までを1つにまとめた給与管理システムです。
**FastAPI（Python）＋ Next.js（TypeScript）** の Web アプリと、Tkinter のデスクトップ版があり、計算ロジックは両方で共通です。

![管理ダッシュボード](docs/images/dashboard.png)

| 給与計算 | 従業員の給与明細 |
|---|---|
| ![給与計算](docs/images/payroll.png) | ![給与明細](docs/images/payslips.png) |

## ✨ 主な機能

**管理者**
- 👤 従業員・雇用条件（月平均所定労働時間、固定残業代など）の管理
- 🕐 勤怠管理・シフト表
- 💰 給与計算 → 内容確認 → 確定（確定した月は勤怠を変更できない）
- 📄 給与明細PDF・給与台帳CSV
- 🏖 有給休暇の申請の承認・却下
- 📊 ダッシュボード：残業時間・人件費の推移、36協定（月45時間）アラート、翌月の簡易予測
- 🔑 ログインアカウントの作成・無効化、操作の監査ログ

**従業員**
- 打刻（出勤・休憩・退勤）、自分の勤怠・シフトの確認
- 確定済みの給与明細の閲覧・PDF保存（自分の分だけ）
- 有給休暇の残日数（目安）の確認と申請

## 🧮 計算ルール（2026年度）

| 項目 | 内容 |
|---|---|
| 勤務時間 | 1分単位で「所定内・時間外・深夜（22〜5時）・休日」に分類。日またぎ勤務、複数休憩に対応 |
| 時間外 | 1日・1週の法定労働時間を超えた分。月60時間超は割増を追加 |
| 割増率 | 時間外 25%・深夜 25%・休日 35%・月60時間超 +25% |
| 健康保険・介護保険 | 協会けんぽ 令和8年度の都道府県別料率（47都道府県、3月分から）。介護保険 1.62%（40〜64歳） |
| 子ども・子育て支援金 | 0.23%（2026年4月分から） |
| 厚生年金 | 18.3%（本人負担は半分） |
| 標準報酬月額 | 健康保険50等級・厚生年金32等級の等級表。未登録の場合は総支給額から仮に決めて警告 |
| 雇用保険 | その月の賃金総額（通勤手当を含む）× 料率（一般の事業：2026年4月から 0.5%、3月まで 0.55%） |
| 端数処理 | 保険料の本人負担は「50銭以下切り捨て、50銭超切り上げ」 |
| 所得税 | 国税庁の月額表CSVがあれば月額表、なければ甲欄は「電算機計算の特例（令和8年分）」で計算 |
| 住民税 | 特別徴収の月額を控除 |

ルールは `rules/2026/*.json` に分けてあり、法改正があったら年度のフォルダを追加・更新して対応します。

```text
rules/2026/
├── labor_rules.json                  # 割増率
├── insurance_rules.json              # 保険料率・加入条件
├── standard_remuneration_rules.json  # 標準報酬月額の等級表
├── tax_rules.json                    # 所得税（電算機計算の特例）
├── allowance_rules.json              # 手当・控除の名前
└── monthly_tax_table.csv             # （任意）国税庁の月額表
```

参考：協会けんぽ「令和8年度都道府県単位保険料率」、厚生労働省「令和8年度雇用保険料率」、国税庁「令和8年分 源泉徴収税額表」「月額表の甲欄を適用する給与等に対する税額の電算機計算の特例」

> 本システムでは、その月の分の保険料をその月の給与から控除します。翌月の給与から控除する会社では、月をずらして扱ってください。

## 🚀 起動方法

### いちばん簡単：Docker

```bash
docker compose up --build
```

- 画面: http://localhost:3000 （管理者 `admin` / `demo1234`、従業員 `e1001` / `demo1234`）
- API ドキュメント: http://localhost:8000/docs

初回起動時に、架空の会社「サンプル株式会社」のデモデータ（従業員4人・6か月分の勤怠）が作成されます。

### 手動で起動する

必要なもの：Python 3.11 以上、Node.js 20 以上

```bash
# 1. バックエンド
python3 -m pip install -r requirements.txt

# デモデータで試す場合
python3 -m scripts.seed_demo                       # data/demo.sqlite3 を作成
export PAYROLL_DB=data/demo.sqlite3

# 自分のデータで使う場合は、最初の管理者を作成
python3 -m scripts.create_admin

export SESSION_SECRET="長いランダムな文字列"
uvicorn webapp.main:app --reload --port 8000
```

```bash
# 2. フロントエンド（別のターミナルで）
cd frontend
npm install
npm run dev        # http://localhost:3000
```

### デスクトップ版（Tkinter）

```bash
python3 main.py    # data/payroll.sqlite3 を使用。ログインには scripts.create_admin で作った管理者を使います
```

## ⚙️ 環境変数

| 名前 | 既定値 | 説明 |
|---|---|---|
| `SESSION_SECRET` | （未設定なら起動ごとにランダム） | ログインのCookieに署名する鍵。**本番では必ず設定** |
| `PAYROLL_DB` | `data/payroll.sqlite3` | SQLite ファイルの場所 |
| `SESSION_MAX_AGE` | `43200`（12時間） | ログインの有効期間（秒） |
| `COOKIE_SECURE` | `0` | HTTPS で運用するときは `1` |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | 画面のURL（カンマ区切り） |
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000` | （フロントエンド）APIのURL |

`.env.example` も参考にしてください。

## 🏗 構成

```text
frontend/ (Next.js)  ──HTTP(Cookie)──▶  webapp/ (FastAPI)  ──▶  services/ (計算ロジック)  ──▶  SQLite / rules/*.json
                                                                   ▲
                                         main.py (Tkinter GUI) ────┘
```

```text
├── webapp/
│   ├── main.py            # アプリの組み立て
│   ├── config.py          # 環境変数
│   ├── deps.py            # DB・ログインユーザー・権限チェック
│   └── routers/           # auth / company / employees / shifts / attendance / payroll / leave / analytics
├── services/
│   ├── overtime_service.py    # 勤務時間の分類（1分単位）
│   ├── payroll_service.py     # 給与計算
│   ├── insurance_service.py   # 社会保険・雇用保険・等級表
│   ├── tax_service.py         # 所得税
│   ├── leave_service.py       # 有給休暇の付与日数
│   ├── analytics_service.py   # ダッシュボードの集計・予測
│   ├── payslip_service.py     # 給与明細PDF
│   └── storage/               # SQLite（テーブルごとに分割）
├── models/                # データクラス
├── rules/2026/            # 年度別ルール
├── scripts/               # create_admin / seed_demo
├── tests/                 # pytest
└── frontend/              # Next.js
```

**設計で気をつけたこと**
- お金は `Decimal`、時間は分単位の整数で扱い、小数の誤差を出さない
- 料率・税額表などのルールはコードから分離し、年度ごとのファイルで管理
- 権限はAPI側でチェック（従業員は自分のデータだけ、確定前の給与明細は見えない）
- パスワードは PBKDF2（20万回）でハッシュ化、ログインCookieは署名付き・有効期限付き
- 給与を確定した月は、勤怠・月次入力を変更できない

## 🧪 テスト

```bash
python3 -m pip install -r requirements-dev.txt
ruff check .
pytest
```

計算ルール（割増・等級表・50銭ルール・雇用保険・所得税）、有給休暇の付与日数、API（ログイン・権限・給与の計算〜確定〜明細）をテストしています。
GitHub Actions で push ごとに、バックエンドのテストとフロントエンドの Lint・型チェック・ビルドを実行します。

## 🔧 今後の拡張

- 賞与計算・年末調整
- 住民税の自治体別対応
- 月額表CSVの取り込みツール
- 変形労働時間制
- AIアシスタント（勤怠・給与データへの質問に答えるチャット）

## ⚠️ 注意事項

本システムは学習・開発目的の給与計算システムです。
給与・社会保険・税金のルールは、年度・地域・事業所・従業員の条件によって異なります。
実際の給与計算に使う場合は、最新の公的情報を確認し、社労士・税理士などの専門家による検証を行ってください。

## 🛠️ 使用技術

Python 3 / FastAPI / SQLite / ReportLab / Tkinter / TypeScript / Next.js / React / pytest / ruff / ESLint / GitHub Actions / Docker
