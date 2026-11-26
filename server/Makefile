CC      = gcc
CFLAGS  = -Wall -Wextra -std=c11 -Iinclude -g -MMD -MP
LDFLAGS = -Llib -lsqlite3 -lm -Wl,-rpath,'$$ORIGIN/../lib'

SRC_DIR = src
OBJ_DIR = obj
BIN_DIR = bin
TARGET  = $(BIN_DIR)/server

SRCS    = $(wildcard $(SRC_DIR)/*.c)
OBJS    = $(patsubst $(SRC_DIR)/%.c, $(OBJ_DIR)/%.o, $(SRCS))
DEPS    = $(OBJS:.o=.d)

.PHONY: all clean run

all: $(TARGET)

$(TARGET): $(OBJS) | $(BIN_DIR)
	$(CC) $(OBJS) -o $(TARGET) $(LDFLAGS)

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c | $(OBJ_DIR)
	$(CC) $(CFLAGS) -c $< -o $@

$(OBJ_DIR) $(BIN_DIR):
	mkdir -p $@

run: $(TARGET)
	./$(TARGET)

clean:
	rm -rf $(OBJ_DIR) $(BIN_DIR)

-include $(DEPS)
# Test độc lập với server mạng/auth; chạy từ thư mục gốc của dự án.
.PHONY: test-room
test-room: | $(BIN_DIR)
	$(CC) $(CFLAGS) tests/test_exam_room.c src/exam_room.c -o $(BIN_DIR)/test_exam_room $(LDFLAGS)
	cd .. && ./server/bin/test_exam_room

# Cầu nối local cho giao diện test; không mở cổng TCP hay bỏ qua auth server thật.
.PHONY: room-demo
room-demo: $(BIN_DIR)/room_demo

$(BIN_DIR)/room_demo: tests/room_demo.c src/exam_room.c include/exam_room.h | $(BIN_DIR)
	$(CC) $(CFLAGS) tests/room_demo.c src/exam_room.c -o $@ $(LDFLAGS)
