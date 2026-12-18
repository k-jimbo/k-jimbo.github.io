---
permalink: /
title: "神保 康紀"
lang: ja
alt_url: /en/
author_profile: true
redirect_from:
  - /about/
  - /about.html
---

<!-- 所属・職位をここに書く（例：○○大学 ○○学部 助教） -->

アディティブマニュファクチャリング（AM，いわゆる3Dプリンティング）を中心に，製造プロセスと設計法の研究に取り組んでいます。
特に，連続炭素繊維強化樹脂（CFRP）を用いた材料押出法の造形・設計技術，ロボットを用いた移動型積層造形，AMによるロボット・柔軟機構の一体製作をテーマとしています。

研究キーワード
------
アディティブマニュファクチャリング／材料押出法／連続繊維強化複合材料（CFRP）／最適設計／移動型積層造形／ソフトロボット

お知らせ
------
{% include news.html lang="ja" limit=5 %}

主要論文
------
{% assign featured = site.data.publications | where_exp: "p", "p.featured" %}
{% include bib-list.html items=featured lang="ja" flat=true %}

→ [業績一覧](/publications/)
