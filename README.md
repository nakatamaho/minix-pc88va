# MINIX for PC-88VA / VA2

| バージョン | 状況 |
|---|---|
| [1.7.5](1.7.5/README.md) | i86 版。VAEG の VA・VA2 で [40 MB SASI HDD](1.7.5/docs/sasi.md) と [2HD フロッピー](1.7.5/docs/pc88va.md) の起動を確認。実機では未確認。 |
| [2.0.4](2.0.4/README.md) | i86 版。VAEG の VA・VA2 で 40 MB SASI HDD と 2HD を起動。GVRAM 256 KiB を使う [896 KiB 版と選択メニュー版](2.0.4/README.md) を用意。 |

## 1.7.5 のビルド

配布物の [nakatamaho/minix](https://github.com/nakatamaho/minix) をこのリポジトリと同じ親ディレクトリに置く。別の場所にある場合は、環境変数 `MINIX_DIR` に配布物リポジトリの絶対パスを指定する。

リポジトリのルートから次のコマンドを実行する。

```sh
cd 1.7.5
make verify
make check-sasi
make check-va
```

[640 KiB と 896 KiB を起動時に選べる実験版](1.7.5/docs/memopt.md) は、同じディレクトリで `make va-memopt` を実行して作成する。

各バージョンのビルド手順と起動スクリプトは、そのバージョンのディレクトリを基準にしている。1.7.5 の新しい生成先は `1.7.5/build/`。移動前の `build/` にある作業用ディスクはそのまま残る。
