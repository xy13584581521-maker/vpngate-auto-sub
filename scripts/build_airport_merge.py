#!/usr/bin/env python3
"""Build a local Japan VPN Gate + airport-front Mihomo config.

The airport subscription URL is read from a local ignored file and is never
printed. The resulting config contains that URL, so keep the output local too.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

import build_clash as bc


def read_airport_url(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        raise RuntimeError(
            "找不到机场订阅文件：%s。请在仓库根目录创建该文件，内容只放一行 HTTPS 订阅地址。" % path
        )
    except OSError:
        raise RuntimeError("无法读取机场订阅文件：%s" % path)

    url = next((line.strip() for line in lines
                if line.strip() and not line.lstrip().startswith("#")), "")
    if not url:
        raise RuntimeError("机场订阅文件为空，请写入一条 HTTPS 订阅地址。")
    try:
        parsed = urllib.parse.urlsplit(url)
        valid = parsed.scheme.lower() == "https" and bool(parsed.hostname)
    except ValueError:
        valid = False
    if not valid or any(ch.isspace() for ch in url):
        raise RuntimeError("机场订阅地址格式不正确；为保护凭据，只接受完整的 HTTPS 地址。")
    return url


def yaml_quote(value):
    # JSON double-quoted strings are valid YAML scalars.
    return json.dumps(value, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(
        description="生成本地机场前置 + 日本 VPN Gate 家宽出口配置")
    parser.add_argument("--airport-url-file", default="airport-subscription.txt",
                        help="本地机场订阅地址文件（默认 airport-subscription.txt）")
    parser.add_argument("--out", default="airport-merge.local.yaml",
                        help="本地输出文件（默认 airport-merge.local.yaml）")
    parser.add_argument("--top-n", type=int, default=8,
                        help="日本主池候选数（默认 8）")
    parser.add_argument("--min-main", type=int, default=3,
                        help="日本主池最低节点数（默认 3）")
    parser.add_argument("--csv", default=None,
                        help="可选：使用本地 VPN Gate CSV 快照")
    args = parser.parse_args()

    try:
        mode = os.stat(args.airport_url_file).st_mode & 0o777
        if mode & 0o077:
            print("WARN: 机场订阅文件权限较宽；建议仅当前用户可读写（Windows 请妥善保管文件）。",
                  file=sys.stderr)
    except OSError:
        pass

    airport_url = read_airport_url(args.airport_url_file)
    raw = bc.fetch_csv_text(args.csv)
    proxy_blocks, _names, report, _verdicts, degraded, _elapsed = (
        bc.build_country_pool(raw, "JP", args.top_n, args.min_main, True)
    )

    if not proxy_blocks:
        raise RuntimeError("本轮没有生成可用日本节点；未覆盖任何已有配置。")

    chained_blocks = []
    node_names = []
    for block in proxy_blocks:
        block = block.rstrip()
        match = re.match(r'\s*- name:\s*"([^"]+)"', block)
        if not match:
            continue
        node_names.append(match.group(1))
        chained_blocks.append(block + '\n    dialer-proxy: "前置"')

    if not chained_blocks:
        raise RuntimeError("日本节点配置解析失败；未覆盖任何已有配置。")

    def group_members(items):
        return "\n".join("      - " + yaml_quote(item) for item in items)

    config = """mixed-port: 7890
allow-lan: false
mode: rule
log-level: info
ipv6: false

dns:
  enable: true
  ipv6: false
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  nameserver:
    - https://8.8.8.8/dns-query#家宽出口
    - https://1.1.1.1/dns-query#家宽出口
  default-nameserver:
    - 223.5.5.5

proxy-providers:
  airport:
    type: http
    url: %s
    interval: 86400
    path: ./airport.yaml
    health-check:
      enable: true
      url: "https://1.1.1.1/cdn-cgi/trace"
      expected-status: 200
      interval: 180

proxies:
%s

proxy-groups:
  - name: "前置"
    type: url-test
    url: "https://1.1.1.1/cdn-cgi/trace"
    expected-status: 200
    interval: 180
    tolerance: 80
    lazy: false
    use:
      - airport
  - name: "家宽出口"
    type: url-test
    url: "https://1.1.1.1/cdn-cgi/trace"
    expected-status: 200
    interval: 180
    tolerance: 80
    lazy: false
    proxies:
%s
  - name: "总出口"
    type: fallback
    url: "https://1.1.1.1/cdn-cgi/trace"
    expected-status: 200
    interval: 180
    lazy: false
    proxies:
      - "家宽出口"
      - "前置"
      - REJECT
  - name: "节点选择"
    type: select
    proxies:
      - "总出口"
      - "家宽出口"
      - "前置"

rules:
  - MATCH,节点选择
""" % (
        yaml_quote(airport_url),
        "\n".join(chained_blocks),
        group_members(node_names),
    )

    out_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp_path = out_path + ".tmp.%d" % os.getpid()
    try:
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(config)
        os.replace(tmp_path, out_path)
        try:
            os.chmod(out_path, 0o600)
        except OSError:
            pass
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    main_count = sum(1 for item in report if item.get("tier") == "main")
    spare_count = sum(1 for item in report if item.get("tier") == "spare")
    print("已生成本地配置：%s" % out_path)
    print("日本节点：%d 个（主池 %d，补位 %d）" %
          (len(chained_blocks), main_count, spare_count))
    if degraded:
        print("提示：本轮 IP 信誉查询有降级，节点排序可能不完整。", file=sys.stderr)
    print("机场订阅地址未打印；请勿上传生成的配置文件。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
