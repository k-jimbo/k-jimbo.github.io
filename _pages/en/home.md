---
permalink: /en/
title: "Koki Jimbo"
lang: en
alt_url: /
author_profile: true
---

<p class="home-position">{{ site.data.profile.position.en }}</p>

My research focuses on additive manufacturing (AM, also known as 3D printing), covering both fabrication processes and design methods.
Current topics include material extrusion with continuous carbon fiber-reinforced polymer (CFRP), mobile additive manufacturing using robots, and one-piece fabrication of robots and compliant mechanisms by AM.

Research Keywords
------
<p class="keyword-list">{{ site.data.profile.keywords.en | join: " / " }}</p>

News
------
{% include news.html lang="en" limit=5 %}

Selected Publications
------
{% assign featured = site.data.publications | where_exp: "p", "p.featured" %}
{% include bib-list.html items=featured lang="en" flat=true %}

→ [All publications](/en/publications/)
