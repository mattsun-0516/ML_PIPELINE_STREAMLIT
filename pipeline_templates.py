IMPORT_TEMPLATE = """
# ライブラリのインポート
import json
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.linear_model import LogisticRegression
"""

ACCESS_TEMPLATE = """
# アクセス情報をJSONから読み込む
with open("config.json", "r") as f:
    config = json.load(f)

user = config["snowflake"]["user"]
password = config["snowflake"]["password"]
account = config["snowflake"]["account"]
warehouse = config["snowflake"]["warehouse"]
role = config["snowflake"]["role"]
"""

READ_TRAIN_TABLE_TEMPLATE = """
# 学習用テーブルを読み込む
def read_table(database, schema, table):
    # 接続情報
    conn = snowflake.connector.connect(
        user=user,
        password=password,
        account=account,
        warehouse=warehouse,
        database=database,
        schema=schema,
        role=role
    )
    query = f"SELECT * FROM {{table}}"
    df = pd.read_sql(query, conn)
    return df

train_data = {{}}
for i, (database, schema, table) in enumerate({tables}):
    if i == 0:
        train_data["tatget"] = read_table(database, schema, table)
    else:
        train_data["source"+str(i)] = read_table(database, schema, table)
"""

CREATE_FEATURES_TEMPLATE = """
# 学習の設定
target_column = "{target_column}"
model_type = "{model_type}"

X_train = train_data["source1"].drop(columns=target_column)
y_train = train_data["tatget"][target_column]
"""

PREPROCESSING_TEMPLATE = """
# 前処理
numeric_features = ["PCLASS", "AGE", "SIBSP", "PARCH", "FARE"]
categorical_features = ["SEX", "EMBARKED"]

numeric_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
])

categorical_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocess = ColumnTransformer(
    transformers=[
        ("num", numeric_transformer, numeric_features),
        ("cat", categorical_transformer, categorical_features),
    ]
)
"""

CLASSIFICATION_MODEL_TEMPLATE = """
# モデル設定
model = LogisticRegression(max_iter=1000)
clf = Pipeline(steps=[
    ("preprocess", preprocess),
    ("model", model),
])

# 学習
clf.fit(X_train, y_train)
"""

REGRESSION_MODEL_TEMPLATE = """
# モデル設定
print("後日実装")
"""

READ_PREDICTION_TABLE_TEMPLATE = """
# 予測テーブル読み込み
pred_data = {{}}
for i, (database, schema, table) in enumerate({tables}):
    if i == 0:
        pred_data["tatget"] = read_table(database, schema, table)
    else:
        pred_data["source"+str(i)] = read_table(database, schema, table)
"""

PREDICTION_TEMPLATE = """
# 予測実行
test_X = pred_data[f"source1"].drop(columns=target_column)
test_pred = clf.predict(test_X)
"""

UPLOAD_SNOWFLAKE_DB_TEMPLATE = """
# 予測結果をsnowflakeへ保存
# 接続情報
conn = snowflake.connector.connect(
    user=user,
    password=password,
    account=account,
    warehouse=warehouse,
    database="{database}",
    schema="{schema}",
    role=role
)

# アップロードするpandasデータフレーム
submission = pd.DataFrame({{
    "PASSENGERID": pred_data["source1"]["PASSENGERID"],
    "SURVIVED": test_pred.astype(int)
}})

upload_table_name = "{table}"
success, nchunks, nrows, _ = write_pandas(
    conn,
    submission,
    table_name=upload_table_name,
    auto_create_table=True,   # ← テーブル無ければ作る
    overwrite=True,           # ← 既存なら中身を入れ替え
    quote_identifiers=True
)
conn.close()
"""
