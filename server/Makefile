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