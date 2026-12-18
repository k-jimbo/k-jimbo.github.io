---
permalink: /en/cv/
title: "CV"
lang: en
alt_url: /cv/
author_profile: true
---

<!-- Generated from the CSV files in data/site/ (education, degrees, research_experience, ...) -->
{% assign cv = site.data.cv %}

Current Position
------
<p>{{ cv.current.en }}</p>

Employment
------
{% include dated-list.html items=cv.experience lang="en" empty="Coming soon." %}

Education
------
{% include dated-list.html items=cv.education lang="en" empty="Coming soon." %}

Degrees
------
{% include dated-list.html items=cv.degrees lang="en" empty="Coming soon." %}

Committee Memberships
------
{% include dated-list.html items=cv.committees lang="en" empty="Coming soon." %}

Professional Memberships
------
{% include dated-list.html items=cv.memberships lang="en" empty="Coming soon." %}

Teaching
------
{% include dated-list.html items=cv.teaching lang="en" empty="Coming soon." %}
