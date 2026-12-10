# -*- coding: utf-8 -*-
"""기록 CSV 를 읽어 분류별로 묶어 보는 프로그램.

실행
    python main.py                  config.py 에 적힌 도메인으로 분석
    python main.py 공부시간          도메인을 골라 분석
    python main.py 공부시간 월별     분석 뒤에 과목별 월별 비교 표를 덧붙임
    python main.py 공부시간 월별 저장  월별 비교 표를 결과/공부시간_월별.csv 로도 저장
"""
import csv
import os
import sys

import config

도움말 = """쓰는 법 (낱말 순서는 상관없습니다)
  python main.py                  config.py 에 적힌 도메인으로 분석
  python main.py 공부시간          도메인을 골라 분석
  python main.py 공부시간 월별     분석 뒤에 과목별 월별 비교 표를 덧붙임
  python main.py 공부시간 월별 저장  월별 비교 표를 결과/공부시간_월별.csv 로도 저장"""


def 읽기(경로):
    """CSV 파일을 읽어 사전 목록으로 돌려준다."""
    행들 = []
    with open(경로, encoding="utf-8") as f:
        for 행 in csv.DictReader(f):
            행들.append(행)
    return 행들


def 분류_정리(이름, 설정):
    """분류 이름을 하나로 맞춘다.

    1) 띄어쓰기를 모두 없앤다      "수 학", "수학 " → "수학"
    2) config.py 의 「별칭」 표에 있는 이름은 바꾼다 (대소문자 무시)
                                   "Math" → "수학", "English" → "영어"
    """
    이름 = "".join(이름.split())
    별칭 = {k.lower(): v for k, v in 설정.get("별칭", {}).items()}
    return 별칭.get(이름.lower(), 이름)


def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        분류 = 분류_정리(행[설정["분류열"]], 설정)
        원값 = 행[설정["수치열"]]

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        try:
            값 = int(원값)
        except ValueError:
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 분류별_통계(남김):
    """남은 기록을 한 번 훑으며, 분류마다 합계 · 건수 · 최댓값을 함께 센다.

    돌려주는 모양:  {"수학": {"합계": 4019, "건수": 31, "최댓값": 231}, ...}
    """
    통계 = {}
    for 날짜, 분류, 값 in 남김:
        if 분류 not in 통계:
            통계[분류] = {"합계": 0, "건수": 0, "최댓값": 값}
        칸 = 통계[분류]
        칸["합계"] = 칸["합계"] + 값
        칸["건수"] = 칸["건수"] + 1
        칸["최댓값"] = max(칸["최댓값"], 값)
    return 통계


def 순위표_출력(제목, 통계, 항목, 단위):
    """통계에서 한 항목(합계 · 건수 · 최댓값)을 골라 큰 것부터 한 줄씩 찍는다."""
    print()
    print("[%s]" % 제목)
    for 분류 in sorted(통계, key=lambda k: -통계[k][항목]):
        print("  %-12s %10s %s" % (분류, format(통계[분류][항목], ","), 단위))


def 분석하고_출력하기(남김, 설정):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    단위 = 설정["단위"]
    통계 = 분류별_통계(남김)

    순위표_출력("분류별 합계", 통계, "합계", 단위)
    순위표_출력("분류별 건수", 통계, "건수", "건")
    순위표_출력("분류별 최댓값", 통계, "최댓값", 단위)

    print()
    if len(남김) > 0:
        전체합 = 0
        for 날짜, 분류, 값 in 남김:
            전체합 = 전체합 + 값
        print("전체 평균: %.1f %s" % (전체합 / len(남김), 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")


def 월별_합계(남김):
    """분류마다 달(YYYY-MM)별 합계를 낸다.

    돌려주는 것:  ({"수학": {"2026-03": 1200, ...}, ...},  ["2026-03", "2026-04", ...])
    """
    표 = {}
    달들 = []
    for 날짜, 분류, 값 in 남김:
        달 = 날짜[:7]
        if 달 not in 달들:
            달들.append(달)
        if 분류 not in 표:
            표[분류] = {}
        표[분류][달] = 표[분류].get(달, 0) + 값
    return 표, sorted(달들)


def 기록한_날_수(남김):
    """달마다 기록이 있는 날짜가 며칠인지 센다.  {"2026-03": 25, ...}"""
    날짜들 = {}
    for 날짜, 분류, 값 in 남김:
        날짜들.setdefault(날짜[:7], set()).add(날짜)
    return {달: len(모음) for 달, 모음 in 날짜들.items()}


def 월별_비교_출력(남김, 설정):
    """분류별 · 월별 합계 표와, 달마다 하루 평균을 찍는다.

    달마다 기록한 날 수가 달라서 (예: 마지막 달은 중간까지만 기록),
    합계만이 아니라 하루 평균도 같이 보여 준다.
    """
    단위 = 설정["단위"]
    표, 달들 = 월별_합계(남김)
    날수 = 기록한_날_수(남김)

    print()
    print("[월별 비교 — %s별 합계 (%s)]" % (설정["분류열"], 단위))
    print("  %-10s" % 설정["분류열"] + "".join("%10s" % 달 for 달 in 달들))
    for 분류 in sorted(표, key=lambda k: -sum(표[k].values())):
        print("  %-10s" % 분류 + "".join("%10s" % format(표[분류].get(달, 0), ",") for 달 in 달들))
    전체 = [sum(표[분류].get(달, 0) for 분류 in 표) for 달 in 달들]
    print("  %-10s" % "전체" + "".join("%10s" % format(v, ",") for v in 전체))
    print("  %-10s" % "기록한 날" + "".join("%9d일" % 날수[달] for 달 in 달들))
    print("  %-10s" % "하루 평균" + "".join("%10.1f" % (v / 날수[달]) for v, 달 in zip(전체, 달들)))


def 월별_표_저장(남김, 설정, 폴더="결과"):
    """월별 비교 표를 CSV 로 저장하고, 저장한 경로를 돌려준다.

    열: 분류 · 각 달 · 합계 /  맨 아래 줄: 전체
    엑셀에서 열어도 한글이 깨지지 않도록 utf-8-sig 로 쓴다.
    """
    표, 달들 = 월별_합계(남김)
    os.makedirs(폴더, exist_ok=True)
    경로 = os.path.join(폴더, "%s_월별.csv" % 설정["이름"])
    with open(경로, "w", encoding="utf-8-sig", newline="") as f:
        쓰개 = csv.writer(f)
        쓰개.writerow([설정["분류열"]] + 달들 + ["합계"])
        for 분류 in sorted(표, key=lambda k: -sum(표[k].values())):
            칸 = [표[분류].get(달, 0) for 달 in 달들]
            쓰개.writerow([분류] + 칸 + [sum(칸)])
        전체 = [sum(표[분류].get(달, 0) for 분류 in 표) for 달 in 달들]
        쓰개.writerow(["전체"] + 전체 + [sum(전체)])
    return 경로


def 인자_해석(인자들):
    """명령줄 낱말을 (도메인, 월별, 저장) 으로 바꾼다. 모르는 낱말이 있으면 ValueError."""
    도메인 = config.사용할_도메인
    월별 = False
    저장 = False
    for 낱말 in 인자들:
        if 낱말 in config.DOMAINS:
            도메인 = 낱말
        elif 낱말 == "월별":
            월별 = True
        elif 낱말 == "저장":
            저장 = True
        else:
            raise ValueError("알 수 없는 낱말입니다: %s  (도메인: %s)"
                             % (낱말, " / ".join(config.DOMAINS)))
    if 저장 and not 월별:
        raise ValueError("「저장」은 「월별」과 함께 씁니다.  예) python main.py %s 월별 저장" % 도메인)
    return 도메인, 월별, 저장


def main(인자들=None):
    if 인자들 is None:
        인자들 = sys.argv[1:]
    try:
        도메인, 월별, 저장 = 인자_해석(인자들)
    except ValueError as 오류:
        print(오류)
        print()
        print(도움말)
        sys.exit(1)

    설정 = config.DOMAINS[도메인]
    print("=== %s 분석 ===" % 설정["이름"])

    try:
        행들 = 읽기(설정["파일"])
    except FileNotFoundError:
        print("데이터 파일이 없습니다: %s" % 설정["파일"])
        sys.exit(1)
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    분석하고_출력하기(남김, 설정)
    if 월별:
        월별_비교_출력(남김, 설정)
    if 저장:
        경로 = 월별_표_저장(남김, 설정)
        print()
        print("월별 비교 표를 저장했습니다: %s" % 경로)


if __name__ == "__main__":
    main()
