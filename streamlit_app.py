import streamlit as st
from snowflake.snowpark.context import get_active_session
import importlib
from pipeline_templates import (
    IMPORT_TEMPLATE,
    ACCESS_TEMPLATE,
    READ_TRAIN_TABLE_TEMPLATE,
    CREATE_FEATURES_TEMPLATE,
    PREPROCESSING_TEMPLATE,
    CLASSIFICATION_MODEL_TEMPLATE,
    REGRESSION_MODEL_TEMPLATE,
    READ_PREDICTION_TABLE_TEMPLATE,
    PREDICTION_TEMPLATE,
    UPLOAD_SNOWFLAKE_DB_TEMPLATE
)

def fetch_table(full_name: str, row_limit: int):
    """指定テーブルをLIMIT付きで取得してDataFrameを返す（Streamlit表示用）"""
    session = get_active_session()
    sql = "SELECT * FROM {full_name} LIMIT {row_limit}".format(
        full_name=full_name,
        row_limit=int(row_limit),
    )
    df = session.sql(sql).to_pandas()
    return df

st.set_page_config(page_title="Multi Table Viewer", layout="wide")
session = get_active_session()

st.title("📊 Create ML-Pipeline-Code (Python)")
st.caption("ターゲット・ソーステーブルを選択し、モデル生成のコードを出力します。")

# -----------------------------
# Helpers
# -----------------------------
def fetch_names(sql: str) -> list[str]:
    rows = session.sql(sql).collect()
    return [str(r["name"]) for r in rows]

def quote_ident(name: str) -> str:
    s = str(name)
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = s.replace('"', '""')
    return '"' + s + '"'

def fq(db: str, sch: str, tbl: str) -> str:
    return f"{quote_ident(db)}.{quote_ident(sch)}.{quote_ident(tbl)}"

def get_columns(database, schema, table):
    df = session.sql(f"""
        SELECT COLUMN_NAME, DATA_TYPE
        FROM {database}.INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = '{schema}'
        AND TABLE_NAME = '{table}'
        ORDER BY ORDINAL_POSITION
    """).to_pandas()
    return df

# -----------------------------
# Sidebar
# -----------------------------
with st.sidebar:
    st.header("⚙️ Settings")
    # n_tables = st.number_input("表示するテーブル数", min_value=1, max_value=10, value=2, step=1)
    row_limit = st.number_input("各テーブルの行数上限 (LIMIT)", min_value=10, max_value=20000, value=1000, step=100)
    show_generated_code = st.checkbox("生成した“Streamlitなしコード”を表示", value=True)

st.divider()

# テーブル選択用関数 ##############################################################################
def select_table(db_key, sch_key, tbl_key):
    # データベースのリストをロード
    try:
        databases = fetch_names("SHOW DATABASES")
    except Exception as e:
        st.error(f"SHOW DATABASES failed: {e}")
        st.stop()

    # 使用するテーブルを選択
    c1, c2, c3 = st.columns(3)
    with c1:
        db = st.selectbox("Database", databases, key=db_key)

    with c2:
        try:
            schemas = fetch_names(f"SHOW SCHEMAS IN DATABASE {quote_ident(db)}")
        except Exception as e:
            st.error(f"SHOW SCHEMAS failed : {e}")
            st.stop()
        sch = st.selectbox("Schema", schemas, key=sch_key)

    with c3:
        try:
            tables = fetch_names(f"SHOW TABLES IN SCHEMA {quote_ident(db)}.{quote_ident(sch)}")
        except Exception as e:
            st.error(f"SHOW TABLES failed : {e}")
            st.stop()
        tbl = st.selectbox("Table", tables, key=tbl_key)
    return (db, sch, tbl)

# テーブル表示用関数 ##############################################################################
def disp_table(db, sch, tbl, title, row_limit):
    full_name = fq(db, sch, tbl)
    with st.expander(f"{title} : {db}.{sch}.{tbl}", expanded=True):
        try:
            df = fetch_table(full_name, row_limit)
            st.write(f"Rows shown: {len(df):,} (LIMIT {int(row_limit):,})")
            st.dataframe(df, use_container_width=True)
        except Exception as e:
            st.error(f"Query failed for {db}.{sch}.{tbl}: {e}")


# ターゲットテーブルの選択と表示 ##############################################################################
st.header("①ターゲットテーブルの選択")
target_selection = select_table(db_key="db_target", sch_key="sch_target", tbl_key="tbl_target")
disp_table(target_selection[0], target_selection[1], target_selection[2], "Target table", row_limit)

st.subheader("モデルタイプを選択してください")
model_type = st.selectbox("Model type", ["分類", "回帰"], key="model_type")

st.subheader("目的変数を選択してください")
columns_df = get_columns(target_selection[0], target_selection[1], target_selection[2])
target_column = st.selectbox("Target column", columns_df, key=f"target_column")

if model_type == "分類":
    st.subheader("正例・負例を選択してください")

st.divider()

# ソーステーブルの選択と表示 ##############################################################################
st.header("②ソーステーブルの選択")
n_tables = st.number_input("ソーステーブルの数", min_value=1, max_value=10, value=2, step=1)
source_selections = []
for i in range(int(n_tables)):
    st.subheader(f"Table {i+1}")
    source_selection = select_table(db_key=f"db_source{i+1}", sch_key=f"sch_source{i+1}", tbl_key=f"tbl_source{i+1}")
    source_selections.append(source_selection)
    disp_table(source_selection[0], source_selection[1], source_selection[2], f"Source Table {i}", row_limit)
st.divider()


# ソーステーブルの選択と表示 ##############################################################################
st.header("③ERの設定")
# ERの設定→ 辞書型で保存
# ERの可視化

st.divider()


# 予測用ターゲットテーブルの選択と表示 ##############################################################################
st.header("④予測用ターゲットテーブルの選択")
target_selection_pred = select_table(db_key="db_target_pred", sch_key="sch_target_pred", tbl_key="tbl_target_pred")
disp_table(target_selection_pred[0], target_selection_pred[1], target_selection_pred[2], "Target table", row_limit)
st.divider()

# 予測用ソーステーブルの選択と表示 ##############################################################################
st.header("⑤予測用ソーステーブルの選択")
source_selections_pred = []
for i in range(int(n_tables)):
    st.subheader(f"Table {i+1}")
    source_selection_pred = select_table(db_key=f"db_source{i+1}_pred", sch_key=f"sch_source{i+1}_pred", tbl_key=f"tbl_source{i+1}_pred")
    source_selections_pred.append(source_selection_pred)
    disp_table(source_selection_pred[0], source_selection_pred[1], source_selection_pred[2], f"Source Table {i}", row_limit)
st.divider()

# = コード生成 ==============================================================================
# ライブラリのインポート
import_code_text = IMPORT_TEMPLATE

# snowflakeへのアクセス情報
access_code_text = ACCESS_TEMPLATE

# 学習用テーブルの読み込み
tables = [target_selection] + source_selections
read_train_table_code_text = READ_TRAIN_TABLE_TEMPLATE.format(
    tables=tables
)

# 特徴量
create_features_code_text = CREATE_FEATURES_TEMPLATE.format(
    target_column = target_column,
    model_type = model_type
)

# 前処理
preprocessing_code_text = PREPROCESSING_TEMPLATE

# MLモデル学習
if model_type == "分類":
    model_code_text = CLASSIFICATION_MODEL_TEMPLATE
elif model_type == "回帰":
    model_code_text = REGRESSION_MODEL_TEMPLATE

# 予測用テーブルの読み込み
tables_pred = [target_selection_pred] + source_selections_pred
read_prediction_table_code_text = READ_PREDICTION_TABLE_TEMPLATE.format(
    tables=tables_pred
)

# 予測実行
prediction_code_text = PREDICTION_TEMPLATE

# 予測結果をsnowflakeへ保存
upload_snowflake_db_code_text = UPLOAD_SNOWFLAKE_DB_TEMPLATE.format(
    database = "TITANIC", # 保存先のDB名
    schema = "PUBLIC", # 保存先先のスキーマ名
    table = "RESULT_TABLE" # 保存先のテーブル名
)

# テンプレートコードを結合
if show_generated_code:
    st.header("Pythonコード")
    code_text = "\n".join([
        import_code_text,
        access_code_text,
        read_train_table_code_text,
        create_features_code_text,
        preprocessing_code_text,
        model_code_text,
        read_prediction_table_code_text,
        prediction_code_text,
        upload_snowflake_db_code_text
    ])
    st.code(code_text, language="python")
