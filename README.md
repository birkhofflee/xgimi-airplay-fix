# XGIMI AirPlay 修复

近期的 iOS / macOS 更新后（至少 iOS 27 / macOS 27 起），用 iPhone 或 Mac 通过 AirPlay 投屏到极米（XGIMI）投影机，会出现**黑屏或花屏，声音变成爆音**。这个项目修好这个问题，**不需要改动系统分区**。

> English summary: fixes black screen / garbled video / audio pops when casting via AirPlay from recent iOS/macOS (27+) to XGIMI projectors. The receiver never advertises legacy pairing, so new clients skip pair-verify, and XGIMI's RPiPlay-derived receiver then derives the wrong AES key. The fix turns that feature bit on, via bind mounts over the vendor files.

## 测试过的机型

| 机型 | 型号代码 | 芯片 | Android | 固件 | 状态 |
|---|---|---|---|---|---|
| 极米 RS20 Ultra Max 高亮版 | G0078 | MediaTek MT5877 | 14 | 1.6.52 | ✅ 可用 |

其他使用同一套投屏程序（`com.xgimi.wirelessscreen`）的机型可能也适用。修补脚本只接受测试过的原厂文件，遇到不同的文件会直接停下，不会乱改；如果想在其他固件上尝试，可以用 `./deploy.sh <IP> --force`。如果你的机型能用，欢迎开 issue 反馈。

## 需要的条件

- 先装好 [ADB Guard（xgimi-adb）](https://github.com/birkhofflee/xgimi-adb)：用 U 盘就能安装，它会打开需要密钥的网络 ADB（root），并在每次开机时自动重新应用这个修复（修复本身重启后就会失效）。照它的说明授权这台电脑（「允许新电脑连接」）后，`adb connect 投影机IP:5555` 能连上即可。
- 电脑上有 `adb` 和 `python3`。

## 安装

```sh
git clone https://github.com/birkhofflee/xgimi-airplay-fix.git
cd xgimi-airplay-fix
./deploy.sh 192.168.x.x        # 换成投影机的 IP
```

`deploy.sh` 会：

1. 从**你自己的投影机**下载两个原厂文件（本项目不分发任何极米的文件），用 `tools/patch_airplay.py` 生成修补版。
2. 把补丁文件和 `airplay.sh` 放到投影机的 `/data/local/tmp/adbguard/boot.d/`，并立刻应用。

生效后就能直接用 AirPlay 投影。连接会比以前多等一两秒，因为多了配对验证这一步。

## 开关与移除

在电脑上运行：

```sh
adb shell sh /data/local/tmp/adbguard/boot.d/airplay.sh disable   # 还原原厂，之后开机也不会再应用
adb shell sh /data/local/tmp/adbguard/boot.d/airplay.sh enable    # 重新启用
adb shell sh /data/local/tmp/adbguard/boot.d/airplay.sh status    # 查看目前状态
```

想完全移除，运行 `disable` 后删掉 `/data/local/tmp/adbguard/boot.d/airplay*`；没装 ADB Guard 的话，重启也会恢复原状。

## 原理

### 为什么坏掉

AirPlay 接收端会通过 mDNS 广播一组 `features` 标志位。极米的接收端（改自开源的 RPiPlay）没有打开第 27 位（legacy pairing）。新版 iOS / macOS 看到这一位没开，就跳过 `pair-verify`。

但极米的程序不管有没有做过 `pair-verify`，都会拿配对时算出的共享密钥去推导音视频的 AES 密钥。没做 `pair-verify` 时这个密钥是全 0，推导出来的密钥是错的，所以画面黑屏或花屏，声音变成爆音。新版 [UxPlay](https://github.com/FDH2/UxPlay) 只在密钥存在时才这样推导，所以没有这个问题。

### 修法

把第 27 位打开，让 iPhone 和 Mac 照完整流程做 `pair-setup` 与 `pair-verify`。需要改两个地方：

- `libapscore.so`：AirPlay 协议本体里的 features 字符串 `0x527FFFF7,0x1E` 改成 `0x5A7FFFF7,0x1E`，只改 1 个 byte。
- `wirelessscreen.apk`：`XgimiMDNS` 通过 mDNS 广播的 features 字符串改成 `0x5A7FFFE7,0x1E`。
  - 顺便拿掉第 4 位，是为了让 dex 的字符串表维持排序、不出现重复字符串。
  - 改完后重新计算 dex 的 checksum 和 SHA-1，以及 zip 的 CRC。

补丁文件用 **bind mount** 覆盖在 `/vendor` 原本的文件上，再重启投屏服务。`/vendor` 本身没有被修改。

## 项目结构

```
deploy.sh               一键安装
tools/patch_airplay.py  从原厂文件生成补丁文件
device/airplay.sh       在投影机上以 root 运行：apply / enable / disable / status
```

## 注意事项

- 这个项目会在投影机上以 root 执行命令，请先看过代码再使用，风险自负。
- 固件更新后，`airplay.sh` 会因为原厂文件的哈希不同而停止应用，AirPlay 会回到原本的状态，但不会造成损坏。届时重新运行 `./deploy.sh` 即可（新固件若未经测试，需加 `--force`）。
- 本项目与极米、联发科、Apple 无关。

## 致谢

- [UxPlay](https://github.com/FDH2/UxPlay)、[RPiPlay](https://github.com/FD-/RPiPlay)：开源的 AirPlay 接收端，用来对照问题出在哪里。
- [code-ant/z7x-adb](https://github.com/code-ant/z7x-adb)：打开极米网络 ADB 的工具与教程。

## 许可证

MIT
