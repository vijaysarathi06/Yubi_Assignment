.PHONY: run test benchmark docker-build docker-run

run:
	docker compose up --build

docker-build:
	docker build -t voiceguard:latest .

docker-run: docker-build
	docker run --rm -p 8000:8000 voiceguard:latest

test:
	backend/.venv/Scripts/python.exe -m pytest -v

benchmark:
	backend/.venv/Scripts/python.exe benchmarks/load_test.py --url http://127.0.0.1:8000 --requests 100 --concurrency 1,10,25,50
