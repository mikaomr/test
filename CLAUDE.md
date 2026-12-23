# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 概要

Web 上で読んでいて分からない英単語を溜める単語帳ツール。標準ライブラリのみの単一ファイル Python アプリ ([vocab.py](vocab.py))。ビルド・lint・テストの仕組みはない。

## コマンド

```
python3 vocab.py serve    # ローカルサーバー起動 (http://127.0.0.1:8765)。引数なしでも同じ
python3 vocab.py list     # 溜めた単語を TSV で表示
python3 vocab.py export   # Anki 取り込み用 anki.txt を書き出す
```

## アーキテクチャ

- **保存先**: [vocab.csv](vocab.csv) に追記する。列は `FIELDS` (word, meaning, sentence, url, title, added)。DB はない。`anki.txt` は `export` で生成される出力。
- **HTTP**: `http.server` の `Handler`。ルートは `GET /` (一覧)、`GET /add` (保存フォーム)、`GET /export` (anki.txt を書き出す)、`POST /save` (CSV に追記)。HTML は各関数が文字列で組み立て、`page()` で共通の `<style>` に包む。テンプレートエンジンは使っていない。
- **ブックマークレット**: `BOOKMARKLET` が、選択した単語・それを含む1文・URL・タイトルを `/add?...` にクエリで渡し、ポップアップを開く。一覧ページに登録用リンクとして埋め込まれる。この JS を変えるときは、Python の文字列としてのエスケープと、JS 側の正規表現のエスケープ (`\\s`) が二重になる点に注意する。
- **テーマ**: ダークモードは一覧ページのみ (`page(..., themed=True)`)。OS 設定に追従し、ボタンで上書きした値は localStorage に保存する。`/add` などほかのページは対応していない。
- **HTML エスケープ**: 画面に出す値は `esc()` を通す。Anki 用の裏面では例文のみ `html.escape` し、意味は生のまま出力する。

## 注意点

- サーバーは `127.0.0.1` のみで待ち受ける。`POST /save` に CSRF / Origin チェックがなく、`GET /export` はファイルを書き込む。ローカル専用の前提で作られている。
