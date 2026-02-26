# query_template.py
from snowflake.snowpark.context import get_active_session

def fetch_table(full_name: str, row_limit: int):
    """指定テーブルをLIMIT付きで取得してDataFrameを返す（Streamlit表示用）"""
    session = get_active_session()
    sql = "SELECT * FROM {full_name} LIMIT {row_limit}".format(
        full_name=full_name,
        row_limit=int(row_limit),
    )
    df = session.sql(sql).to_pandas()
    return df

def render_plain_code(full_names: list[str], row_limit: int) -> str:
    """
    Streamlitを除いた“実行可能なPythonコード”を生成して返す
    - full_names: 例 ['"DB"."SCHEMA"."TABLE"', ...]
    """
    # ユーザー提示のテンプレートを、複数テーブルに対応する形で出力
    code = """\
import pandas as pd
from snowflake.snowpark.context import get_active_session

session = get_active_session()
row_limit = {row_limit}

full_names = {full_names}

for full_name in full_names:
    sql = f"SELECT * FROM {{full_name}} LIMIT {{int(row_limit)}}"
    df = session.sql(sql).to_pandas()
    print("=" * 80)
    print(full_name)
    print(df)
""".format(
        row_limit=int(row_limit),
        full_names=repr(list(full_names)),
    )
    return code