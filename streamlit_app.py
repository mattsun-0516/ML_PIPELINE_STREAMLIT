import streamlit as st
from snowflake.snowpark.context import get_active_session
import importlib
import query_template

# 念のためリロード（Snowflake Streamlitでのimportキャッシュ対策）
importlib.reload(query_template)
fetch_table = query_template.fetch_table
render_plain_code = query_template.render_plain_code

st.set_page_config(page_title="Multi Table Viewer", layout="wide")
session = get_active_session()

st.title("📊 Multi Table Viewer (Streamlit in Snowflake)")
st.caption("複数テーブルを選択して表示し、その後にStreamlitなしの実行コードも出力します。")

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

# -----------------------------
# Load DB list
# -----------------------------
try:
    databases = fetch_names("SHOW DATABASES")
except Exception as e:
    st.error(f"SHOW DATABASES failed: {e}")
    st.stop()

selections = []


# -----------------------------
# ターゲットテーブルの選択
# -----------------------------
st.header(f"①ターゲットテーブルの選択")
c1, c2, c3 = st.columns(3)

with c1:
    db_target = st.selectbox("Database", databases, key=f"db_target")

with c2:
    try:
        schemas = fetch_names(f"SHOW SCHEMAS IN DATABASE {quote_ident(db_target)}")
    except Exception as e:
        st.error(f"SHOW SCHEMAS failed : {e}")
        st.stop()
    sch_target = st.selectbox("Schema", schemas, key=f"sch_target")

with c3:
    try:
        tables = fetch_names(f"SHOW TABLES IN SCHEMA {quote_ident(db_target)}.{quote_ident(sch_target)}")
    except Exception as e:
        st.error(f"SHOW TABLES failed : {e}")
        st.stop()
    tbl_target = st.selectbox("Table", tables, key=f"tbl_target")

st.caption(f"選択: `{db_target}.{sch_target}.{tbl_target}`")
st.divider()

# -----------------------------
# ターゲットテーブルの表示
# -----------------------------
st.subheader("✅ Selected Tables Preview")
full_name_target = fq(db_target, sch_target, tbl_target)
with st.expander(f"Target Table : {db_target}.{sch_target}.{tbl_target}", expanded=True):
    try:
        df = fetch_table(full_name_target, row_limit)
        st.write(f"Rows shown: {len(df):,} (LIMIT {int(row_limit):,})")
        st.dataframe(df, use_container_width=True)
    except Exception as e:
        st.error(f"Query failed for {db_target}.{sch_target}.{tbl_target}: {e}")

# -----------------------------
# ターゲットテーブルの選択
# -----------------------------
st.subheader("目的変数を選んでください")
columns_df = get_columns(db_target, sch_target, tbl_target)
target_col = st.selectbox("Target column", columns_df, key=f"target_col")

# ===============================================================================

# -----------------------------
# ソーステーブルの選択
# -----------------------------
st.header(f"②ソーステーブルの選択")
n_tables = st.number_input("ソーステーブルの数", min_value=1, max_value=10, value=2, step=1)
for i in range(int(n_tables)):
    st.subheader(f"Table {i+1}")
    c1, c2, c3 = st.columns(3)

    with c1:
        db = st.selectbox("Database", databases, key=f"db_{i}")

    with c2:
        try:
            schemas = fetch_names(f"SHOW SCHEMAS IN DATABASE {quote_ident(db)}")
        except Exception as e:
            st.error(f"SHOW SCHEMAS failed (Table {i+1}): {e}")
            st.stop()
        sch = st.selectbox("Schema", schemas, key=f"sch_{i}")

    with c3:
        try:
            tables = fetch_names(f"SHOW TABLES IN SCHEMA {quote_ident(db)}.{quote_ident(sch)}")
        except Exception as e:
            st.error(f"SHOW TABLES failed (Table {i+1}): {e}")
            st.stop()
        tbl = st.selectbox("Table", tables, key=f"tbl_{i}")

    selections.append((db, sch, tbl))
    st.caption(f"選択: `{db}.{sch}.{tbl}`")
    st.divider()

# -----------------------------
# ソーステーブルの表示
# -----------------------------
st.subheader("✅ Selected Tables Preview")

full_names = []
for idx, (db, sch, tbl) in enumerate(selections, start=1):
    full_name = fq(db, sch, tbl)
    full_names.append(full_name)

    with st.expander(f"Source Table {idx}: {db}.{sch}.{tbl}", expanded=True):
        try:
            df = fetch_table(full_name, row_limit)
            st.write(f"Rows shown: {len(df):,} (LIMIT {int(row_limit):,})")
            st.dataframe(df, use_container_width=True)
        except Exception as e:
            st.error(f"Query failed for {db}.{sch}.{tbl}: {e}")

# ===============================================================================

# -----------------------------
# Generate "plain python" code
# -----------------------------
if show_generated_code:
    st.divider()
    st.header("🧾 Generated Python Code (No Streamlit)")

    code_text = render_plain_code(full_names=full_names, row_limit=int(row_limit))
    st.code(code_text, language="python")