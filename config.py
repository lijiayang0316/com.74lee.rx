# 储冰检查 API 配置文件

# API 基础地址
BASE_URL = "http://36.140.192.250:8017"

# API 端点
ENDPOINTS = {
    "upload": "/api/v1/uploads/files",
    "video_inspection": "/api/v1/inspections/video",
    "results": "/api/v1/inspections/results"
}

# 巡检项编码（制冰机开门检测）
ITEM_CODE = "000012"

# 设备ID（测试用）
DEVICE_ID = "test_device_001"

# 请求超时（秒）
TIMEOUT = 900
