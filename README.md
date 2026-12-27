# MINIX 1.7.5 for PC-88VA

PC-88VA 移植の比較元は、IBM PC 互換機用の MINIX 1.7.5 i86 版。移植用のコードは `pc88va/` に置き、比較元を保存している。

## 移植元

- 配布物は [nakatamaho/minix の固定コミット](https://github.com/nakatamaho/minix/tree/33776be476aa613865b01cb518b6a24cabef762c/1.7.5/MINIX) にある。
- 注釈付きタグ `minix-1.7.5` は SYS.TAZ と CMD.TAZ の原本を展開したコミット `a2b11cb215aa52eed96dd573893dec57a851a19b` を指す。Git ツリーは `4898460f8b233e2581de43b9b53b3d7ecf7cfe05`。
- `include/`、`src/`、`man/` は MINIX の `/usr` 以下に対応する。全 2,184 ファイルの内容と実行属性を保存した。配布用の終了マーカー `/tmp/LAST` と空ディレクトリは除外した。所有者、更新時刻、詳細なパーミッションの原本は配布アーカイブにある。
- i86 と共有する他機種用ソースも原本に含めた。実行対象は i86 のリアルモードに限定する。
- 当時の [src/LICENSE](src/LICENSE) は原文を保存した。旧版にも適用される [2000 年の BSD ライセンスへの変更](https://minix1.woodhull.com/faq/mxlicense.html) と [旧版への適用についての説明](https://minix1.woodhull.com/index1.html) を参照。個別の著作権表示も各ファイルに残している。

## 照合方法

隣の `../minix` に配布物を置く。別の場所を使う場合は `MINIX_DIR` にリポジトリのルートを指定する。

```sh
python3 tools/verify_source.py
git diff minix-1.7.5 -- include src man
```

検証スクリプトは [5 ファイルの SHA-256](reference/media.sha256) を照合する。配布物が Git 管理されている場合は [固定コミット](reference/upstream.commit) の各ファイルとも比較する。続いて作業ツリーの原本との差を調べる。移植を始めた後は差が出るため、配布物のみ確認する場合は `--media-only`、別の新規ディレクトリに原本を展開する場合は `--extract build/original` を使う。

## i86 リファレンス

[HDD 起動とセルフビルド](docs/i86-hdd.md) は配布アーカイブを直接使う。ここでのソース編集は既存の仮想 HDD には反映されない。初回の再ビルドでは配布版と 110,080 バイトすべてが一致した。

```sh
./run-i86-hdd.sh check
sha256sum -c reference/kernel.sha256
```

上記はそれぞれ、セルフビルド済みの `build/ref.img` と取り出した `build/1.7.5r0` がある環境用。これらの生成物は Git から除外している。

## Linux クロスビルド

[Linux 用のビルド手順](docs/cross.md)に従い、`tools/cross/build.sh` で作業ツリーから i86 のブートイメージを生成できる。

## PC-88VA

[2HD ブートローダ](docs/boot.md)の単体試験は `make probe` で作成できる。比較元の IBM PC 用カーネルは実行せず、ロードの検証後に停止する。
