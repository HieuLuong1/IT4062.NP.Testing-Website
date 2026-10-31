# Makefile gốc điều phối toàn dự án SOICTest (IT4062)

.PHONY: all build-server run-server run-client clean

all: build-server

build-server:
	$(MAKE) -C server

run-server: build-server
	./server/bin/soictest_server

run-client:
	python3 client/main.py

clean:
	$(MAKE) -C server clean

