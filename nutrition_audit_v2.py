"""메뉴 데이터 매크로 일관성 자동 검증 스크립트 (v2 - 상세 CSV 저장 기능 추가).
칼로리 = 단백질*4 + 지방*9 + 탄수화물*4 공식으로 역산해서 표기 칼로리와 비교.
재매핑 후 이 스크립트를 다시 돌려서 이상치가 얼마나 줄었는지 확인하면 됨.

사용법:
    python3 nutrition_audit_v2.py 파일명.csv
    -> 같은 폴더에 "이상치_상세_YYYYMMDD.csv" 파일이 생성됨
"""
import pandas as pd
import sys
from datetime import date

def audit(csv_path: str, threshold: float = 0.5) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    # 컬럼명이 파일마다 다를 수 있어서 자동으로 맞춰줌
    col_map = {}
    for target, candidates in {
        "brand": ["brand", "브랜드"],
        "menu": ["menu", "menu_name", "메뉴"],
        "calories": ["calories", "calories_kcal_corrected", "칼로리"],
        "protein": ["protein", "protein_g_corrected", "단백질"],
        "fat": ["fat", "fat_g_corrected", "지방"],
        "carbs": ["carbs", "carbs_g_corrected", "탄수화물"],
    }.items():
        for c in candidates:
            if c in df.columns:
                col_map[target] = c
                break
        else:
            raise KeyError(f"'{target}'에 해당하는 컬럼을 못 찾았어요. 실제 컬럼명: {list(df.columns)}")

    df["calc_kcal"] = df[col_map["protein"]] * 4 + df[col_map["fat"]] * 9 + df[col_map["carbs"]] * 4
    df["diff_ratio"] = (df["calc_kcal"] - df[col_map["calories"]]).abs() / df[col_map["calories"]].replace(0, pd.NA)

    case_a = df[df[col_map["protein"]] * 4 > df[col_map["calories"]]].copy()
    case_a["flag_reason"] = "단백질 칼로리가 전체 칼로리 초과"
    case_b = df[df["diff_ratio"] > threshold].copy()
    case_b["flag_reason"] = f"매크로 역산 칼로리가 표기 칼로리와 {int(threshold*100)}%+ 차이"
    case_c = df[(df[col_map["calories"]] < 5) & (df[col_map["calories"]] > 0)
                & (df[col_map["protein"]] + df[col_map["fat"]] + df[col_map["carbs"]] > 5)].copy()
    case_c["flag_reason"] = "칼로리가 비정상적으로 작음(5 미만)"

    flagged = pd.concat([case_a, case_b, case_c]).drop_duplicates(
        subset=[col_map["brand"], col_map["menu"]], keep="first"
    )

    out_cols = [col_map["brand"], col_map["menu"], col_map["calories"], col_map["protein"],
                col_map["fat"], col_map["carbs"], "calc_kcal", "diff_ratio", "flag_reason"]
    result = flagged[out_cols].copy()
    result.columns = ["brand", "menu", "표기_칼로리", "표기_단백질", "표기_지방", "표기_탄수화물",
                       "매크로_역산_칼로리", "오차율", "flag_reason"]
    result["매크로_역산_칼로리"] = result["매크로_역산_칼로리"].round(1)
    result["오차율(%)"] = (result["오차율"] * 100).round(1)
    result = result.drop(columns=["오차율"])
    return result.sort_values("오차율(%)", ascending=False)

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/menus.csv"
    result = audit(path)
    print(f"이상치 의심 행: {len(result)}개")
    if len(result):
        print(result["brand"].value_counts())
        out_name = f"이상치_상세_{date.today().strftime('%Y%m%d')}.csv"
        result.to_csv(out_name, index=False, encoding="utf-8-sig")
        print(f"\n상세 리스트 저장 완료 -> {out_name}")
        print("(같은 폴더에 생겼어요. 엑셀/구글시트로 열어보세요)")

