"""异步TCP代理：监听 listen_port，转发到 target_host:target_port，
双向注入固定延迟（模拟公网RTT）。用法：
  python delay_proxy.py --listen 5087 --target 127.0.0.1:5086 --delay-ms 23
DySCo 边缘 gRPC 连本代理端口，即可在单机上复现 AutoDL↔VPS 实测的 ~46ms RTT。
"""
import argparse, asyncio


async def pipe(reader, writer, delay_ms, label):
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle(client_r, client_w, target_host, target_port, delay_ms):
    loop = asyncio.get_event_loop()
    t_r, t_w = await asyncio.open_connection(target_host, target_port)
    await asyncio.gather(
        pipe(client_r, t_w, delay_ms, "c2t"),
        pipe(t_r, client_w, delay_ms, "t2c"),
    )


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, required=True)
    ap.add_argument("--target", type=str, required=True)  # host:port
    ap.add_argument("--delay-ms", type=float, default=23.0)
    args = ap.parse_args()
    thost, tport = args.target.rsplit(":", 1)
    server = await asyncio.start_server(
        lambda r, w: handle(r, w, thost, int(tport), args.delay_ms),
        "127.0.0.1", args.listen)
    print(f"delay proxy {args.listen} -> {args.target} +{args.delay_ms}ms/dir", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
