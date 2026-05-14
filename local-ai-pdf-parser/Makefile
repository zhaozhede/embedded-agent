ROOT_DIR := $(abspath ..)
-include $(ROOT_DIR)/.env
VENV ?= $(ROOT_DIR)/.venv
PYTHON ?= $(VENV)/bin/python
PIP ?= $(PYTHON) -m pip

export MOONSHOT_API_KEY
export DEEPSEEK_API_KEY

.PHONY: help help-en install web clean clean-all test

help:
	@echo "Local AI PDF Parser - embedded-agent 内置手册解析模块:"
	@echo ""
	@echo "  make install    创建/更新根目录统一虚拟环境"
	@echo "  make web        启动 Web 服务并自动打开浏览器"
	@echo "  make clean      清理临时文件 (data/tmp, data/cache)"
	@echo "  make clean-all  删除全部数据（含上传文件和解析结果），需二次确认"
	@echo "  make test       运行 pytest 测试套件"
	@echo "  make help       显示此中文帮助"
	@echo "  make help-en    Show English help"
	@echo ""
	@echo "快速开始: cd .. && make install && make manual-web"
	@echo "访问地址: http://127.0.0.1:7860"

help-en:
	@echo "Local AI PDF Parser - embedded-agent manual parser module:"
	@echo ""
	@echo "  make install    Create/update the single root virtualenv"
	@echo "  make web        Start the web server and open browser"
	@echo "  make clean      Remove temporary files (data/tmp, data/cache)"
	@echo "  make clean-all  Delete ALL data including uploads and parsed files (confirmation required)"
	@echo "  make test       Run pytest test suite"
	@echo "  make help       Show this Chinese help"
	@echo "  make help-en    Show English help"
	@echo ""
	@echo "Quick start: cd .. && make install && make manual-web"
	@echo "Then open:   http://127.0.0.1:7860"

install:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r $(ROOT_DIR)/requirements.txt

web:
	@echo "Checking port 7860..."
	@PIDS=$$(lsof -ti:7860 2>/dev/null | tr '\n' ' ' || ss -tlnp 2>/dev/null | grep ':7860' | sed -n 's/.*pid=\([0-9]*\).*/\1/p' | tr '\n' ' '); \
	if [ -n "$$PIDS" ]; then \
		echo "Port 7860 is occupied by PID $$PIDS, stopping gracefully..."; \
		kill -TERM $$PIDS 2>/dev/null; \
		sleep 2; \
		REMAINING=""; \
		for pid in $$PIDS; do \
			if kill -0 $$pid 2>/dev/null; then \
				REMAINING="$$REMAINING $$pid"; \
			fi; \
		done; \
		if [ -n "$$REMAINING" ]; then \
			echo "PID $$REMAINING still running, forcing kill..."; \
			kill -KILL $$REMAINING 2>/dev/null; \
			sleep 1; \
		fi; \
		STILL=""; \
		for pid in $$PIDS; do \
			if kill -0 $$pid 2>/dev/null; then \
				STILL="$$STILL $$pid"; \
			fi; \
		done; \
		if [ -n "$$STILL" ]; then \
			echo "Warning: failed to stop PID $$STILL"; \
		else \
			echo "All occupied processes stopped"; \
		fi; \
	else \
		echo "Port 7860 is free"; \
	fi
	PYTHONPATH=$(ROOT_DIR)/local-ai-pdf-parser $(PYTHON) -m app.main --web --open-browser

clean:
	rm -rf data/tmp data/cache

clean-all:
	@echo "This will delete all uploaded and parsed files."
	@read -p "Type YES to continue: " confirm; \
	if [ "$$confirm" = "YES" ]; then rm -rf data; else echo "Cancelled."; fi

test:
	PYTHONPATH=$(ROOT_DIR)/local-ai-pdf-parser $(PYTHON) -m pytest tests -q
