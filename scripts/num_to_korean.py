"""숫자를 한글 읽기로 변환 (TTS 전처리용)
TTS가 한자어 숫자를 잘못 읽는 문제 방지를 위해
'육' → '유', '십' 등을 자연스러운 발음으로 표기
"""
import re


def _digit_korean(d: int) -> str:
    """한 자릿수 → 한글 (TTS 친화적)"""
    return ['영', '일', '이', '삼', '사',
            '오', '육', '칠', '팔', '구'][d]


def _int_to_korean(n: int) -> str:
    """정수를 한글 읽기로 변환 — TTS 최적화"""
    if n == 0:
        return '영'
    if n < 0:
        return '마이너스 ' + _int_to_korean(-n)

    parts = []

    # 조 단위
    if n >= 1_0000_0000_0000:
        jo = n // 1_0000_0000_0000
        n %= 1_0000_0000_0000
        parts.append(_under_10000(jo) + '조')

    # 억 단위
    if n >= 1_0000_0000:
        eok = n // 1_0000_0000
        n %= 1_0000_0000
        parts.append(_under_10000(eok) + '억')

    # 만 단위
    if n >= 1_0000:
        man = n // 1_0000
        n %= 1_0000
        parts.append(_under_10000(man) + '만')

    # 천 이하
    if n > 0:
        parts.append(_under_10000(n))

    return ' '.join(parts)


def _under_10000(n: int) -> str:
    """1~9999를 한글로"""
    result = ''

    cheon = n // 1000
    n %= 1000
    if cheon == 1:
        result += '천'
    elif cheon > 1:
        result += _digit_korean(cheon) + '천'

    baek = n // 100
    n %= 100
    if baek == 1:
        result += '백'
    elif baek > 1:
        result += _digit_korean(baek) + '백'

    sip = n // 10
    n %= 10
    if sip == 1:
        result += '십'
    elif sip > 1:
        result += _digit_korean(sip) + '십'

    if n > 0:
        result += _digit_korean(n)

    return result


def _decimal_to_korean(decimal_str: str) -> str:
    """소수점 이하를 한자리씩 읽기"""
    return '점 ' + ' '.join(_digit_korean(int(d)) for d in decimal_str if d.isdigit())


def number_to_korean(text: str) -> str:
    """텍스트 내 숫자를 한글 읽기로 변환"""

    # 1) 억원, 만원 등 복합 단위 (2600억원 → 이천육백억 원)
    def replace_money_unit(m):
        num = int(m.group(1).replace(',', ''))
        large = m.group(2)  # 억/만/조
        won = m.group(3) or ''  # 원 (있을 수도 없을 수도)

        # 숫자 × 큰단위로 계산
        multiplier = {'억': 1_0000_0000, '만': 1_0000, '조': 1_0000_0000_0000}
        full_num = num * multiplier.get(large, 1)
        korean = _int_to_korean(full_num)

        if won:
            korean += ' ' + won
        return korean

    text = re.sub(
        r'(\d[\d,]*)\s*(억|만|조)\s*(원|달러|엔)?',
        replace_money_unit, text
    )

    # 2) 소수점 + 단위 (37.4% → 삼십칠 점 사 퍼센트)
    def replace_decimal_unit(m):
        integer = int(m.group(1).replace(',', ''))
        decimal = m.group(2)
        unit = m.group(3)
        korean = _int_to_korean(integer) + ' ' + _decimal_to_korean(decimal)
        # 단위 변환
        unit_map = {'%': '퍼센트'}
        korean += ' ' + unit_map.get(unit, unit)
        return korean

    text = re.sub(
        r'(\d[\d,]*)\.([\d]+)\s*(%|퍼센트|배|명|원|위|건|편|회)',
        replace_decimal_unit, text
    )

    # 소수점 (단위 없음)
    def replace_decimal_bare(m):
        integer = int(m.group(1).replace(',', ''))
        decimal = m.group(2)
        return _int_to_korean(integer) + ' ' + _decimal_to_korean(decimal)

    text = re.sub(r'(\d[\d,]*)\.([\d]+)', replace_decimal_bare, text)

    # 3) 정수 + 단위 (180편 → 백팔십 편)
    def replace_int_unit(m):
        num = int(m.group(1).replace(',', ''))
        unit = m.group(2)
        unit_map = {'%': '퍼센트'}
        return _int_to_korean(num) + ' ' + unit_map.get(unit, unit)

    text = re.sub(
        r'(\d[\d,]*)\s*(원|명|개|건|편|회|번|위|배|%|퍼센트|년|월|일|시간|시|분|초|주|학기|학년|장|권|페이지|km|m|kg|g|cm|mm|대|곳|종|가지)',
        replace_int_unit, text
    )

    # 4) 연도 패턴 (남은 4자리)
    def replace_year(m):
        num = int(m.group(1))
        if 1900 <= num <= 2100:
            return _int_to_korean(num)
        return m.group(0)

    text = re.sub(r'\b(\d{4})\b', replace_year, text)

    # 5) 남은 숫자 (콤마 포함)
    def replace_remaining(m):
        num = m.group(0).replace(',', '')
        try:
            return _int_to_korean(int(num))
        except ValueError:
            return m.group(0)

    text = re.sub(r'\d[\d,]+', replace_remaining, text)

    # 공백 정리
    text = re.sub(r'\s+', ' ', text).strip()
    return text


if __name__ == '__main__':
    tests = [
        "2600억원의 피해가 발생했습니다",
        "37.4%로 증가했습니다",
        "2024년 12월 29일",
        "1위를 차지했습니다",
        "약 2,500만명이 이용했습니다",
        "전년 대비 15.2% 감소",
        "사고 발생 후 3일 만에",
        "총 180편의 항공편이 취소",
        "약 1조 2000억원",
    ]
    for t in tests:
        result = number_to_korean(t)
        print(f"  원문: {t}")
        print(f"  변환: {result}")
        print()
