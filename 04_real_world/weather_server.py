"""
================================================================================
FastMCP 실전 01: 날씨 MCP 서버
================================================================================

실제 서비스에 가까운 날씨 정보 MCP 서버입니다.

이 예제에서 보여주는 기술:
  - 비동기 HTTP 요청 처리 (실제 API 대신 시뮬레이션)
  - Context를 활용한 진행상황 보고 및 로깅
  - Pydantic으로 복잡한 데이터 구조 정의
  - 리소스와 도구의 조합
  - 에러 처리 및 재시도 패턴
  - Lifespan으로 HTTP 클라이언트 관리

실제 환경에서는 OpenWeatherMap, WeatherAPI 등의 실제 API를 사용합니다.
이 예제에서는 API 없이도 학습할 수 있도록 시뮬레이션 데이터를 사용합니다.

================================================================================
"""

import asyncio
import random
from contextlib import asynccontextmanager
from typing import Optional
from pydantic import BaseModel, Field
from fastmcp import FastMCP, Context


# ============================================================
# 데이터 모델 정의
# ============================================================

class WeatherData(BaseModel):
    """날씨 데이터 모델"""
    city: str = Field(description="도시 이름")
    temperature: float = Field(description="현재 온도 (섭씨)")
    feels_like: float = Field(description="체감 온도 (섭씨)")
    humidity: int = Field(description="습도 (%)", ge=0, le=100)
    condition: str = Field(description="날씨 상태 (맑음, 흐림, 비 등)")
    wind_speed: float = Field(description="풍속 (m/s)")
    visibility: int = Field(description="가시거리 (km)")


class ForecastDay(BaseModel):
    """하루 예보 모델"""
    date: str = Field(description="날짜 (YYYY-MM-DD)")
    min_temp: float = Field(description="최저 온도")
    max_temp: float = Field(description="최고 온도")
    condition: str = Field(description="날씨 상태")
    precipitation: float = Field(description="강수 확률 (%)", ge=0, le=100)


# ============================================================
# 날씨 데이터 시뮬레이션 (실제로는 API 호출)
# ============================================================
# 주요 도시의 날씨 시뮬레이션 데이터
CITY_BASE_WEATHER = {
    "서울": {"temp_base": 5, "condition_pool": ["맑음", "흐림", "구름조금"]},
    "부산": {"temp_base": 10, "condition_pool": ["맑음", "맑음", "흐림"]},
    "제주": {"temp_base": 15, "condition_pool": ["맑음", "흐림", "비"]},
    "도쿄": {"temp_base": 8, "condition_pool": ["맑음", "구름조금", "흐림"]},
    "뉴욕": {"temp_base": 2, "condition_pool": ["맑음", "흐림", "눈"]},
    "런던": {"temp_base": 8, "condition_pool": ["흐림", "비", "구름조금"]},
    "파리": {"temp_base": 10, "condition_pool": ["맑음", "흐림", "비"]},
    "시드니": {"temp_base": 22, "condition_pool": ["맑음", "맑음", "구름조금"]},
}

async def _simulate_weather_api(city: str) -> Optional[dict]:
    """
    날씨 API 호출 시뮬레이션

    실제 코드에서는 다음과 같이 API를 호출합니다:
    ```python
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"https://api.openweathermap.org/data/2.5/weather",
            params={"q": city, "appid": API_KEY, "units": "metric"}
        )
        return response.json()
    ```
    """
    await asyncio.sleep(0.2)  # API 호출 지연 시뮬레이션

    city_data = CITY_BASE_WEATHER.get(city)
    if not city_data:
        return None

    base_temp = city_data["temp_base"]
    # 랜덤으로 약간의 변동 추가
    temperature = base_temp + random.uniform(-5, 5)
    condition = random.choice(city_data["condition_pool"])

    return {
        "city": city,
        "temperature": round(temperature, 1),
        "feels_like": round(temperature - random.uniform(0, 3), 1),
        "humidity": random.randint(40, 90),
        "condition": condition,
        "wind_speed": round(random.uniform(0.5, 8), 1),
        "visibility": random.randint(5, 20),
    }

async def _simulate_forecast_api(city: str, days: int) -> Optional[list]:
    """날씨 예보 API 시뮬레이션"""
    await asyncio.sleep(0.3)

    city_data = CITY_BASE_WEATHER.get(city)
    if not city_data:
        return None

    import datetime
    base_temp = city_data["temp_base"]
    today = datetime.date.today()

    forecasts = []
    for i in range(days):
        date = today + datetime.timedelta(days=i + 1)
        temp_variation = random.uniform(-3, 3)
        min_temp = base_temp + temp_variation - random.uniform(2, 5)
        max_temp = base_temp + temp_variation + random.uniform(2, 5)

        forecasts.append({
            "date": date.strftime("%Y-%m-%d"),
            "min_temp": round(min_temp, 1),
            "max_temp": round(max_temp, 1),
            "condition": random.choice(city_data["condition_pool"]),
            "precipitation": round(random.uniform(0, 80), 1),
        })

    return forecasts


# ============================================================
# Lifespan - HTTP 클라이언트 관리
# ============================================================

@asynccontextmanager
async def weather_lifespan(server: FastMCP):
    """날씨 서버 생명주기"""
    print("[날씨 서버] 시작 중...")

    # 실제 환경에서는 여기서 httpx.AsyncClient를 초기화합니다
    # 하나의 클라이언트를 재사용하면 연결 풀이 활용되어 효율적입니다
    # async with httpx.AsyncClient(timeout=10.0) as client:
    #     yield {"http_client": client, "api_key": os.getenv("WEATHER_API_KEY")}

    # 시뮬레이션용 상태
    state = {
        "query_count": 0,
        "supported_cities": list(CITY_BASE_WEATHER.keys())
    }

    print(f"[날씨 서버] 지원 도시: {', '.join(state['supported_cities'])}")
    print("[날씨 서버] 준비 완료!")

    yield state

    print(f"[날씨 서버] 종료. 총 {state['query_count']}회 조회됨")


# ============================================================
# FastMCP 서버 설정
# ============================================================
mcp = FastMCP(
    name="날씨 MCP 서버",
    instructions="""날씨 정보를 제공하는 서버입니다.
지원 도시: 서울, 부산, 제주, 도쿄, 뉴욕, 런던, 파리, 시드니""",
    lifespan=weather_lifespan
)


# ============================================================
# 도구 정의
# ============================================================

@mcp.tool()
async def get_current_weather(city: str, ctx: Context) -> dict:
    """
    지정한 도시의 현재 날씨를 조회합니다.

    지원 도시: 서울, 부산, 제주, 도쿄, 뉴욕, 런던, 파리, 시드니

    Args:
        city: 날씨를 조회할 도시 이름
        ctx: MCP Context
    """
    state = ctx.lifespan_context
    state["query_count"] += 1

    await ctx.info(f"'{city}' 날씨 조회 중...")

    # API 호출 (시뮬레이션)
    weather_data = await _simulate_weather_api(city)

    if weather_data is None:
        supported = ", ".join(CITY_BASE_WEATHER.keys())
        return {
            "success": False,
            "error": f"'{city}'는 지원하지 않는 도시입니다",
            "supported_cities": supported
        }

    # Pydantic으로 데이터 검증
    weather = WeatherData(**weather_data)

    await ctx.info(f"'{city}' 날씨 조회 완료: {weather.condition}, {weather.temperature}°C")

    return {
        "success": True,
        "city": weather.city,
        "현재온도": f"{weather.temperature}°C",
        "체감온도": f"{weather.feels_like}°C",
        "날씨": weather.condition,
        "습도": f"{weather.humidity}%",
        "풍속": f"{weather.wind_speed}m/s",
        "가시거리": f"{weather.visibility}km",
    }


@mcp.tool()
async def get_weather_forecast(
    city: str,
    days: int = 3,
    ctx: Context = None
) -> dict:
    """
    지정한 도시의 날씨 예보를 조회합니다.

    Args:
        city: 예보를 조회할 도시 이름
        days: 예보 일수 (1-7일, 기본값: 3)
        ctx: MCP Context
    """
    # 입력값 검증
    days = max(1, min(days, 7))  # 1~7일 범위로 제한

    if ctx:
        await ctx.info(f"'{city}' {days}일 예보 조회 중...")

    forecasts_data = await _simulate_forecast_api(city, days)

    if forecasts_data is None:
        return {
            "success": False,
            "error": f"'{city}'는 지원하지 않는 도시입니다"
        }

    # Pydantic으로 각 예보 데이터 검증
    forecasts = [ForecastDay(**f) for f in forecasts_data]

    return {
        "success": True,
        "city": city,
        "예보_일수": days,
        "예보": [
            {
                "날짜": f.date,
                "최저온도": f"{f.min_temp}°C",
                "최고온도": f"{f.max_temp}°C",
                "날씨": f.condition,
                "강수확률": f"{f.precipitation}%"
            }
            for f in forecasts
        ]
    }


@mcp.tool()
async def compare_weather(cities: list[str], ctx: Context) -> dict:
    """
    여러 도시의 날씨를 동시에 비교합니다.
    asyncio.gather()로 병렬 요청하여 빠르게 조회합니다.

    Args:
        cities: 비교할 도시 목록 (최대 5개)
        ctx: MCP Context
    """
    if len(cities) > 5:
        return {"success": False, "error": "최대 5개 도시만 비교할 수 있습니다"}

    await ctx.info(f"{len(cities)}개 도시 날씨 병렬 조회 중: {', '.join(cities)}")

    # 모든 도시 날씨를 동시에 조회 (병렬 처리!)
    tasks = [_simulate_weather_api(city) for city in cities]
    results = await asyncio.gather(*tasks)

    comparison = []
    for city, weather in zip(cities, results):
        if weather:
            comparison.append({
                "도시": city,
                "온도": f"{weather['temperature']}°C",
                "날씨": weather["condition"],
                "습도": f"{weather['humidity']}%"
            })
        else:
            comparison.append({
                "도시": city,
                "오류": "지원하지 않는 도시"
            })

    await ctx.info("비교 완료!")

    return {
        "success": True,
        "비교_결과": comparison
    }


@mcp.tool()
async def get_weather_advice(city: str, ctx: Context) -> dict:
    """
    현재 날씨에 맞는 활동과 의류를 추천합니다.

    Args:
        city: 날씨를 조회할 도시
        ctx: MCP Context
    """
    await ctx.info(f"'{city}' 날씨 조언 생성 중...")

    weather_data = await _simulate_weather_api(city)

    if not weather_data:
        return {"error": f"'{city}'의 날씨 정보를 가져올 수 없습니다"}

    temp = weather_data["temperature"]
    condition = weather_data["condition"]
    humidity = weather_data["humidity"]

    # 온도에 따른 의류 추천
    if temp < 0:
        clothing = "두꺼운 패딩, 장갑, 목도리 착용 필수"
    elif temp < 10:
        clothing = "코트나 두꺼운 재킷, 따뜻한 레이어링"
    elif temp < 20:
        clothing = "가벼운 재킷이나 긴 소매 옷"
    elif temp < 28:
        clothing = "가벼운 옷, 반팔도 가능"
    else:
        clothing = "반팔 및 통기성 좋은 옷, 자외선 차단제 필수"

    # 날씨 상태에 따른 활동 추천
    activity_map = {
        "맑음": ["야외 운동", "소풍", "사진 촬영"],
        "구름조금": ["조깅", "쇼핑", "카페 방문"],
        "흐림": ["실내 활동", "독서", "박물관 방문"],
        "비": ["실내 카페", "영화 감상", "집에서 휴식"],
        "눈": ["눈 구경", "따뜻한 실내 활동"],
    }

    activities = activity_map.get(condition, ["실내 활동 추천"])

    return {
        "도시": city,
        "현재_날씨": f"{condition}, {temp}°C",
        "의류_추천": clothing,
        "추천_활동": activities,
        "우산_필요": condition in ["비", "눈"],
        "고습도_주의": humidity > 80,
    }


# ============================================================
# 리소스 정의
# ============================================================

@mcp.resource("weather://supported-cities")
def get_supported_cities() -> dict:
    """지원하는 도시 목록을 반환합니다."""
    return {
        "지원_도시": list(CITY_BASE_WEATHER.keys()),
        "총_도시수": len(CITY_BASE_WEATHER)
    }


@mcp.resource("weather://city/{city}/current")
async def get_city_weather_resource(city: str) -> dict:
    """
    특정 도시의 날씨를 리소스로 제공합니다.
    tools와 달리 리소스는 캐시될 수 있습니다.
    """
    data = await _simulate_weather_api(city)
    if not data:
        from fastmcp.exceptions import ResourceError
        raise ResourceError(f"'{city}'의 날씨 정보를 찾을 수 없습니다")
    return data


# ============================================================
# 서버 실행
# ============================================================
if __name__ == "__main__":
    print("날씨 MCP 서버를 시작합니다...")
    print()
    print("지원 도시:", ", ".join(CITY_BASE_WEATHER.keys()))
    print()
    print("제공하는 도구:")
    print("  get_current_weather  - 현재 날씨 조회")
    print("  get_weather_forecast - 날씨 예보 조회")
    print("  compare_weather      - 여러 도시 날씨 비교")
    print("  get_weather_advice   - 날씨별 추천")
    print()
    print("제공하는 리소스:")
    print("  weather://supported-cities      - 지원 도시 목록")
    print("  weather://city/{city}/current   - 도시별 날씨 리소스")
    mcp.run()
