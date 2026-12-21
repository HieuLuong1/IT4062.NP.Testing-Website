import asyncio
import time
import statistics

HOST = "127.0.0.1"
PORT = 9090
STAGES = [10, 20, 50, 100, 200, 300, 500]
TIMEOUT = 15.0

PASSWORD = "ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f"
SESSION_ID = "1"
TEST_CMD = f"START_ATTEMPT|{SESSION_ID}\n".encode()

async def read_line(reader):
    return await asyncio.wait_for(reader.readline(), timeout=TIMEOUT)

async def run_client(cid, barrier_event, results):
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(HOST, PORT), timeout=TIMEOUT
        )
        username = f"sv.bench{100 + cid}@sis.hust.edu.vn"
        writer.write(f"LOGIN|{username}|{PASSWORD}\n".encode())
        await writer.drain()
        login_resp = await read_line(reader)
        if not login_resp or login_resp.startswith(b"ERR|"):
            writer.close()
            await writer.wait_closed()
            results.append((False, 0.0, 0, f"LOGIN: {login_resp.decode(errors='ignore').strip()}"))
            return

        await barrier_event.wait()

        t0 = time.perf_counter()
        writer.write(TEST_CMD)
        await writer.drain()
        resp = await read_line(reader)
        dt = (time.perf_counter() - t0) * 1000.0

        writer.close()
        await writer.wait_closed()

        if not resp or resp.startswith(b"ERR|"):
            results.append((False, dt, len(resp), f"START: {resp.decode(errors='ignore').strip()}"))
        else:
            results.append((True, dt, len(resp), None))
    except Exception as e:
        results.append((False, 0.0, 0, str(e)))

async def run_stage(n):
    barrier_event = asyncio.Event()
    results = []
    tasks = [asyncio.create_task(run_client(i, barrier_event, results)) for i in range(n)]

    await asyncio.sleep(1.5)
    t_start = time.perf_counter()
    barrier_event.set()
    await asyncio.gather(*tasks)
    t_total = time.perf_counter() - t_start

    ok = [r for r in results if r[0]]
    fail = [r for r in results if not r[0]]
    latencies = sorted(r[1] for r in ok)
    total_mb = sum(r[2] for r in ok) / (1024 * 1024)

    if latencies:
        p95 = latencies[min(int(len(latencies) * 0.95), len(latencies) - 1)]
        avg = statistics.mean(latencies)
        bw = total_mb / t_total if t_total > 0 else 0
        print(f"n={n:3d} | OK={len(ok):3d} | Fail={len(fail):3d} | Avg={avg:6.1f}ms | P95={p95:6.1f}ms | Max={latencies[-1]:6.1f}ms | BW={bw:5.2f} MB/s")
    else:
        print(f"n={n:3d} | OK=  0 | Fail={len(fail):3d} | Error={fail[0][3] if fail else ''}")

async def main():
    for n in STAGES:
        await run_stage(n)
        await asyncio.sleep(2.0)

if __name__ == "__main__":
    asyncio.run(main())
