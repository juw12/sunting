# Sunting v0 (baseline, before round 1) - evidence sheet

What existed: the Python package (ingest, analyze, planner, style, render, server, engines) and the five-step web page. The sample project rendered a video with the built-in title engine.

Measured or observed at that point:

- Render: frames were dropped at random places in every render (picture shorter than planned, picture and sound of different length). Gate G3 failed.
- Title engines: built-in worked. Remotion timed out in its browser on this network. HyperFrames had not rendered the demo yet.
- No automated tests existed (G1 not runnable). The page had not been run in a real browser (G2 not run).
- Template form showed "0" as the length. Style Lab showed the app logo where a still was missing.
- Learning a style from a link kept the downloaded video in a folder.
- Deleting a saved style that a project still used made the next render fail.
- No README, no changelog file, no licence, no launcher.
- Footage used: 8 synthetic clips with Sony sidecar files. No real camera footage.
