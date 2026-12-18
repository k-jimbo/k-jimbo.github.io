---
permalink: /cv/
title: "経歴"
lang: ja
alt_url: /en/cv/
author_profile: true
---

<!-- 内容は data/site/ の CSV（education, degrees, research_experience など）から生成される -->
{% assign cv = site.data.cv %}

現職
------
<p>{{ cv.current.ja }}</p>

職歴
------
{% include dated-list.html items=cv.experience lang="ja" empty="準備中です。" %}

学歴
------
{% include dated-list.html items=cv.education lang="ja" empty="準備中です。" %}

学位
------
{% include dated-list.html items=cv.degrees lang="ja" empty="準備中です。" %}

委員歴
------
{% include dated-list.html items=cv.committees lang="ja" empty="準備中です。" %}

所属学会
------
{% include dated-list.html items=cv.memberships lang="ja" empty="準備中です。" %}

担当経験のある科目
------
{% include dated-list.html items=cv.teaching lang="ja" empty="準備中です。" %}
