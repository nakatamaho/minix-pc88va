# MINIX 1.7.5 for PC-88VA

PC-88VA 用の MINIX 1.7.5 i86 版。VAEG の VA と VA2 で、40 MB SASI HDD または 2HD からリアルモードで起動できる。HDD 版には `cc`、`make`、ライブラリとソース一式を収録した。実機での動作は未確認。

このページのホスト側のコマンドは、リポジトリのルートから `cd 1.7.5` で移動してから実行する。[起動時にメモリ容量を選択する実験版](docs/memopt.md)も用意している。

## VAEG のホストフォルダー共有

HOSTDRV 版は 80 桁 × 25 行、8 × 16 ドットのブロックカーソルを使用する。起動時に Enter または 5 秒間の無入力で 640 KiB、上段の数字キーで `256` を入力して Enter で 896 KiB になる。

同梱の拡張版VAEGと更新済みHDIで `--hostdrv-minix` を指定すると、`Makefile` や `.profile` などの名前を大文字・小文字を区別して最大14バイトまで扱える。省略時は従来のDOS 8.3形式。旧版の作業用HDIは退避してから起動する。

[Linux・Windows 用 HOSTDRV 専用版](docs/host.md) は `make host` で作成する。Linux では `./run-pc88va.sh va2 host "$HOME/va-share" --hostdrv-minix` で既存フォルダーを選び、root で `mount -r /dev/host /host` を実行する。書き込みには起動時の `--write` と `mount /dev/host /host` が必要。

## 40 MB HDD でセルフビルドする

Linux 上で配布物のリポジトリを `../../minix` に置き、手元の VAEG と ROM の場所を指定する。DOS は不要。

```sh
make check-sasi
export VAEG=/path/to/vaeg
export VAEG_ROMS=/path/to/roms
./run-pc88va.sh va2 sasi
```

`pc88va login:` で `root` と入力する。初期パスワードは空。以下は **MINIX のシェル** で実行する。

```sh
cd /usr/src
make buildworld kernel
make installkernel
halt
```

`PC-88VA halted.` を確認してから VAEG を閉じる。次回も同じコマンドで起動し、`SASI guest kernel` と表示されれば更新完了。元に戻す場合は `/usr/src` で `make restorekernel` を実行して停止・再起動する。

Linux 上で `make test-sasi` を実行すると、専用のテスト環境で MINIX 自身が一通りビルドし、検査済みの `build/va/sasi/self.hdi` を生成する。このディスクを使うには `./run-pc88va.sh va2 self` を実行する。[HDD 版の使い方と検証手順](docs/sasi.md)に作業用コピー、ビルドの範囲、実行時間と制限をまとめた。

![テスト用に起動メッセージを変えたカーネルを VA2 で実行](docs/va-sasi-edit.png)

## 2HD から起動する

コンパイラを含まない小さな構成では、2HD 1 枚でシェルと 2 台のフロッピードライブを使える。

```sh
make check-va
export VAEG=/path/to/vaeg
export VAEG_ROMS=/path/to/roms
./run-pc88va.sh va
```

`pc88va login:` で `root` と入力する。初期パスワードは空。終了時は `halt` を実行し、`PC-88VA halted.` を確認してからエミュレータを閉じる。`./run-pc88va.sh va2` では VA2 用に別のディスクを使用する。

[ビルド、作業用ディスク、ドライバと動作試験](docs/pc88va.md)に詳細をまとめた。起動用の原本は `build/va/minix.d88`。比較元の IBM PC 版とは別に生成する。

![VA で起動した MINIX の root シェル](docs/va-shell.png)

## 移植元

- 配布物は [nakatamaho/minix の固定コミット](https://github.com/nakatamaho/minix/tree/33776be476aa613865b01cb518b6a24cabef762c/1.7.5/MINIX) にある。
- 注釈付きタグ `minix-1.7.5` は SYS.TAZ と CMD.TAZ の原本を展開したコミット `a2b11cb215aa52eed96dd573893dec57a851a19b` を指す。Git ツリーは `4898460f8b233e2581de43b9b53b3d7ecf7cfe05`。
- `include/`、`src/`、`man/` は MINIX の `/usr` 以下に対応する。全 2,184 ファイルの内容と実行属性を保存した。配布用の終了マーカー `/tmp/LAST` と空ディレクトリは除外した。所有者、更新時刻、詳細なパーミッションの原本は配布アーカイブにある。
- i86 と共有する他機種用ソースも原本に含めた。実行対象は i86 のリアルモードに限定する。
- 当時の [src/LICENSE](src/LICENSE) は原文を保存した。旧版にも適用される [2000 年の BSD ライセンスへの変更](https://minix1.woodhull.com/faq/mxlicense.html) と [旧版への適用についての説明](https://minix1.woodhull.com/index1.html) を参照。個別の著作権表示も各ファイルに残している。

## 照合方法

隣の `../../minix` に配布物を置く。別の場所を使う場合は `MINIX_DIR` にリポジトリのルートを指定する。

```sh
python3 tools/verify_source.py
git -C .. diff minix-1.7.5 HEAD:1.7.5 -- include src man
```

検証スクリプトは [5 ファイルの SHA-256](reference/media.sha256) を照合する。配布物が Git 管理されている場合は [固定コミット](reference/upstream.commit) の各ファイルとも比較する。続いて作業ツリーの原本との差を調べる。VA 用の変更は `pc88va/` に置き、ビルド用のコピーにだけ適用する。配布物のみ確認する場合は `--media-only`、別の新規ディレクトリに原本を展開する場合は `--extract build/original` を使う。

## i86 リファレンス

[HDD 起動とセルフビルド](docs/i86-hdd.md) は配布アーカイブを直接使う。ここでのソース編集は既存の仮想 HDD には反映されない。初回の再ビルドでは配布版と 110,080 バイトすべてが一致した。

```sh
./run-i86-hdd.sh check
sha256sum -c reference/kernel.sha256
```

上記はそれぞれ、セルフビルド済みの `build/ref.img` と取り出した `build/1.7.5r0` がある環境用。これらの生成物は Git から除外している。

## Linux クロスビルド

[Linux 用のビルド手順](docs/cross.md)に従い、`make reference` で IBM PC 用の i86 ブートイメージを生成し、配布版と比較する。セルフビルド済みの HDD があれば `make compare-native` で 67 個のオブジェクトから最終イメージまで比較できる。

## ブートローダの単体試験

`make probe` で [2HD ブートローダ](docs/boot.md)の試験用ディスク `build/va/probe.d88` を作成する。このディスクは比較元の IBM PC 用カーネルを読み込み、実行直前に停止する。
