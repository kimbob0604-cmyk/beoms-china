"""중화권 마감 정리에 쓰는 한글 표기: TradingView 업종·섹터 → 한글, 종목 한글 이름 캐시(inputs/name_ko.json).

종목 이름 표기는 사용자가 노션 '중화권 신고가'에 써 온 방식을 따른다(예: 中际旭创 → 중지쉬촹, 冰山冷热 → 빙산냉열).
처음 보는 종목은 글쓰기 단계(close_write.py)가 한 번에 옮겨 캐시에 더하고, 그 전까지는 중국어 약칭을 그대로 쓴다.
"""
import json

import config

NAMES = config.INPUTS / 'name_ko.json'

SECTOR = {
    'Commercial Services': '상업 서비스', 'Communications': '통신', 'Consumer Durables': '내구 소비재', 'Consumer Non-Durables': '필수 소비재',
    'Consumer Services': '소비 서비스', 'Distribution Services': '유통', 'Electronic Technology': '전자 기술', 'Energy Minerals': '에너지',
    'Finance': '금융', 'Health Services': '헬스 서비스', 'Health Technology': '헬스케어', 'Industrial Services': '산업 서비스', 'Miscellaneous': '기타',
    'Non-Energy Minerals': '비철·소재', 'Process Industries': '소재 가공', 'Producer Manufacturing': '산업재', 'Retail Trade': '소매',
    'Technology Services': 'IT 서비스', 'Transportation': '운송', 'Utilities': '유틸리티',
}

INDUSTRY = {
    'Advertising/Marketing Services': '광고·마케팅', 'Aerospace & Defense': '항공우주·방산', 'Agricultural Commodities/Milling': '농산물·사료',
    'Air Freight/Couriers': '항공 화물·택배', 'Airlines': '항공', 'Alternative Power Generation': '신재생 발전', 'Aluminum': '알루미늄',
    'Apparel/Footwear': '의류·신발', 'Apparel/Footwear Retail': '의류 소매', 'Auto Parts: OEM': '자동차 부품', 'Automotive Aftermarket': '자동차 애프터마켓',
    'Beverages: Alcoholic': '주류·백주', 'Beverages: Non-Alcoholic': '음료', 'Biotechnology': '바이오', 'Broadcasting': '방송', 'Building Products': '건자재',
    'Cable/Satellite TV': '케이블·위성 방송', 'Casinos/Gaming': '카지노', 'Catalog/Specialty Distribution': '전문 유통', 'Chemicals: Agricultural': '농화학',
    'Chemicals: Major Diversified': '종합 화학', 'Chemicals: Specialty': '정밀 화학', 'Coal': '석탄', 'Commercial Printing/Forms': '인쇄',
    'Computer Communications': '통신 장비(네트워크)', 'Computer Peripherals': '컴퓨터 주변기기', 'Computer Processing Hardware': '컴퓨터·서버',
    'Construction Materials': '시멘트·건설 소재', 'Consumer Sundries': '생활용품', 'Containers/Packaging': '포장재', 'Contract Drilling': '시추',
    'Data Processing Services': '데이터 처리', 'Department Stores': '백화점', 'Discount Stores': '할인점', 'Drugstore Chains': '약국 체인',
    'Electric Utilities': '전력', 'Electrical Products': '전기 장비', 'Electronic Components': '전자 부품', 'Electronic Equipment/Instruments': '전자 장비·계측',
    'Electronic Production Equipment': '반도체·전자 장비', 'Electronics Distributors': '전자 유통', 'Electronics/Appliance Stores': '가전 유통',
    'Electronics/Appliances': '가전', 'Engineering & Construction': '건설', 'Environmental Services': '환경', 'Finance/Rental/Leasing': '리스·소비자 금융',
    'Financial Conglomerates': '금융 지주', 'Food Distributors': '식품 유통', 'Food Retail': '식품 소매', 'Food: Major Diversified': '종합 식품',
    'Food: Meat/Fish/Dairy': '육류·수산·유제품', 'Food: Specialty/Candy': '가공 식품', 'Forest Products': '목재', 'Gas Distributors': '가스',
    'Home Furnishings': '가구', 'Homebuilding': '주택 건설', 'Hospital/Nursing Management': '병원', 'Hotels/Resorts/Cruise lines': '호텔·리조트',
    'Household/Personal Care': '생활·화장품', 'Industrial Conglomerates': '산업 복합기업', 'Industrial Machinery': '기계', 'Industrial Specialties': '산업 소재',
    'Information Technology Services': 'IT 서비스', 'Insurance Brokers/Services': '보험 중개', 'Integrated Oil': '석유(종합)', 'Internet Retail': '온라인 쇼핑',
    'Internet Software/Services': '인터넷 플랫폼', 'Investment Banks/Brokers': '증권', 'Investment Managers': '자산운용', 'Investment Trusts/Mutual Funds': '투자회사',
    'Life/Health Insurance': '생명보험', 'Major Banks': '대형 은행', 'Major Telecommunications': '통신사', 'Marine Shipping': '해운', 'Media Conglomerates': '미디어',
    'Medical Distributors': '의약품 유통', 'Medical Specialties': '의료기기', 'Medical/Nursing Services': '의료 서비스', 'Metal Fabrication': '금속 가공',
    'Miscellaneous': '기타', 'Miscellaneous Commercial Services': '기타 상업 서비스', 'Miscellaneous Manufacturing': '기타 제조', 'Motor Vehicles': '완성차',
    'Movies/Entertainment': '영화·엔터', 'Multi-Line Insurance': '종합 보험', 'Office Equipment/Supplies': '사무용품', 'Oil & Gas Pipelines': '송유관·가스관',
    'Oil & Gas Production': '석유·가스 생산', 'Oil Refining/Marketing': '정유', 'Oilfield Services/Equipment': '유전 서비스', 'Other Consumer Services': '교육·기타 소비 서비스',
    'Other Consumer Specialties': '기타 소비재', 'Other Metals/Minerals': '비철금속·희토류', 'Other Transportation': '항만·고속도로', 'Packaged Software': '소프트웨어',
    'Personnel Services': '인력 서비스', 'Pharmaceuticals: Generic': '제네릭 제약', 'Pharmaceuticals: Major': '대형 제약', 'Pharmaceuticals: Other': '제약',
    'Precious Metals': '귀금속·금광', 'Property/Casualty Insurance': '손해보험', 'Publishing: Books/Magazines': '출판', 'Publishing: Newspapers': '신문',
    'Pulp & Paper': '제지', 'Railroads': '철도', 'Real Estate Development': '부동산 개발', 'Real Estate Investment Trusts': '리츠', 'Recreational Products': '레저용품',
    'Regional Banks': '지방은행', 'Restaurants': '외식', 'Semiconductors': '반도체', 'Services to the Health Industry': '헬스케어 서비스(CXO)',
    'Specialty Stores': '전문 소매', 'Specialty Telecommunications': '특수 통신', 'Steel': '철강', 'Telecommunications Equipment': '통신 장비·광통신',
    'Textiles': '섬유', 'Tobacco': '담배', 'Tools & Hardware': '공구', 'Trucking': '트럭 운송', 'Trucks/Construction/Farm Machinery': '건설·농기계',
    'Water Utilities': '수도', 'Wholesale Distributors': '도매', 'Wireless Telecommunications': '무선 통신',
}

# 사용자가 노션에 쓴 표기 (11/23·11/26 중화권 신고가). 키: 홍콩 5자리 / A주 6자리
SEED = {
    '02513': '즈푸', '00100': 'MiniMax', '03308': '중지쉬촹 H', '01347': '화훙', '00992': '레노버', '06869': '창페이광섬유', '02476': '성훙과기 H',
    '00981': 'SMIC', '03328': '교통은행 H', '01398': '공상은행 H', '00939': '건설은행 H', '03988': '중국은행 H', '00857': '페트로차이나',
    '00883': 'CNOOC', '01088': '중국선화', '02259': '쯔진황금국제', '02899': '쯔진광업', '02015': '리오토', '09999': '넷이즈', '03690': '메이퇀',
    '09988': '알리바바', '00700': '텐센트', '01810': '샤오미', '09888': '바이두', '01211': 'BYD', '09961': '트립닷컴', '06810': '상미커지',
    '09880': '유비테크', '02272': '커퉈', '00051': '하이강기업', '01280': '치뎬궈펑', '03330': '링바오황금', '01818': '자오진광업', '06181': '라오푸황금',
    '02018': '루이성과기', '02475': '리쉰정밀 H', '00522': 'ASMPT', '01888': '젠타오적층판', '06809': '란치과기 H', '06082': '비런과기',
    '03750': 'CATL H', '02382': '서니옵티컬', '02269': '우시바이오', '03692': '한썬제약', '00151': '왕왕', '09863': '링파오', '09868': '샤오펑',
    '09866': '니오', '01024': '콰이쇼우', '00388': 'HKEX', '01299': 'AIA', '00005': 'HSBC', '01770': '둥팡커마이', '00941': '차이나모바일',
    '02318': '핑안', '09618': '징둥', '06618': '징둥헬스', '01698': '텐센트뮤직', '09660': '호라이즌', '00175': '지리자동차', '02020': '안타스포츠',
    '00020': '센스타임', '00285': 'BYD일렉트로닉', '00268': '킹디',
    '600183': '성이과기', '300308': '중지쉬촹', '300502': '신이성', '002916': '선난회로', '300394': '톈푸통신', '002463': '후뎬', '300476': '성훙과기',
    '000975': '산진국제', '601899': '쯔진광업', '600547': '산둥황금', '601225': '산시석탄', '601088': '중국선화', '601857': '페트로차이나',
    '600938': 'CNOOC', '688012': '중웨이', '688981': 'SMIC A', '002371': '북방화창', '688825': '창신과기', '688795': '무어스레드',
    '688347': '화훙 A', '688256': '캄브리콘', '688802': '무시', '601111': '중국국항', '600029': '남방항공', '601021': '춘추항공',
    '603728': '밍즈전기', '688836': '위수커지', '002050': '싼화즈쿵', '300750': 'CATL', '600467': '하오당자', '000530': '빙산냉열', '002242': '주양',
    '002122': '후이저우즈넝', '605577': '룽반미디어', '600941': '차이나모바일 A', '601838': '청두은행', '601998': '중신은행', '600177': '야거얼',
    '601328': '교통은행', '600919': '장쑤은행', '601658': '우정저축은행', '000001': '핑안은행', '688017': '뤼더셰보', '300413': '망고TV',
    '603103': '헝뎬영시', '300364': '중문온라인', '300251': '광셴미디어', '002739': '루이영화', '600977': '중국영화', '300346': '난다광전',
    '603650': '퉁청신소재', '600489': '중진황금', '601728': '중국전신', '601318': '핑안', '600519': '마오타이', '601939': '건설은행',
    '601398': '공상은행', '601628': '중국인수', '601988': '중국은행', '688041': '하이광신식', '300829': '진단젖산', '002148': '베이웨이커지',
    '601009': '난징은행', '600025': '화넝수력', '600887': '이리', '601000': '탕산항', '600036': '자오상은행', '601012': '룽지', '002594': 'BYD A',
    '601127': '싸이리스', '000858': '우량예', '600900': '창장전력', '601006': '다친철도', '000333': '메이디', '000651': '거리',
}


def names():
    d = dict(SEED)
    if NAMES.exists():
        try:
            d.update(json.loads(NAMES.read_text(encoding='utf-8')))
        except Exception:
            pass
    return d


def add_names(new: dict):
    cur = {}
    if NAMES.exists():
        try:
            cur = json.loads(NAMES.read_text(encoding='utf-8'))
        except Exception:
            cur = {}
    cur.update({k: v for k, v in new.items() if v and k not in SEED})
    NAMES.write_text(json.dumps(dict(sorted(cur.items())), ensure_ascii=False, indent=0), encoding='utf-8')


def ind(x):
    return INDUSTRY.get(x or '', x or '')


def sec(x):
    return SECTOR.get(x or '', x or '')
