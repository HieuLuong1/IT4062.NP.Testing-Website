cmake_minimum_required(VERSION 3.16)
project(soictest_network_server C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
find_package(PkgConfig REQUIRED)
find_package(Threads REQUIRED)
pkg_check_modules(CURL REQUIRED IMPORTED_TARGET libcurl)
pkg_check_modules(JSONC REQUIRED IMPORTED_TARGET json-c)
add_executable(soictest-network-server
  src/main.c
  src/server/network_server.c
  src/connection/client_connection.c
  src/protocol/message.c
  src/backend_client/backend_client.c
  src/handlers/message_dispatcher.c
  src/utils/config.c
)
target_include_directories(soictest-network-server PRIVATE include)
target_compile_options(soictest-network-server PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(soictest-network-server PRIVATE Threads::Threads PkgConfig::CURL PkgConfig::JSONC)
