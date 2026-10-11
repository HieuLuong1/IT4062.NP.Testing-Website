cmake_minimum_required(VERSION 3.16)
project(soictest_network_server C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
find_package(PkgConfig REQUIRED)
find_package(Threads REQUIRED)
pkg_check_modules(CURL REQUIRED libcurl)
pkg_check_modules(JSONC REQUIRED json-c)
add_executable(soictest-network-server
  src/main.c
  src/server/network_server.c
  src/connection/client_connection.c
  src/protocol/message.c
  src/backend_client/backend_client.c
  src/handlers/message_dispatcher.c
  src/utils/config.c
)
target_include_directories(soictest-network-server PRIVATE include ${CURL_INCLUDE_DIRS} ${JSONC_INCLUDE_DIRS})
target_compile_options(soictest-network-server PRIVATE -Wall -Wextra -Wpedantic ${CURL_CFLAGS_OTHER} ${JSONC_CFLAGS_OTHER})
target_link_libraries(soictest-network-server PRIVATE Threads::Threads ${CURL_LIBRARIES} ${JSONC_LIBRARIES})
