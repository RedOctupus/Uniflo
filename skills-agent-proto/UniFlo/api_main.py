"""
FastAPI 服务器启动脚本
用于启动 Uniflo API 服务
"""

import argparse
import uvicorn
from app.logger import logger


def main():
    """启动 FastAPI 服务器"""
    parser = argparse.ArgumentParser(description="启动 Uniflo FastAPI 服务器")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="服务器主机地址")
    parser.add_argument("--port", type=int, default=8000, help="服务器端口")
    parser.add_argument("--reload", action="store_true", help="启用热重载（开发模式）")
    
    args = parser.parse_args()
    
    logger.info(f"启动 Uniflo API 服务器: http://{args.host}:{args.port}")
    logger.info(f"API 文档: http://{args.host}:{args.port}/docs")
    logger.info(f"前端应用: http://localhost:3000")
    
    uvicorn.run(
        "api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()