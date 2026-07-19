# Sample corpus — Meno's knowledge base

This folder is the **default RAG knowledge base** shipped with Meno so the project runs
clone-and-go. Every note here is **original content written for this project** and released
under the repo's MIT license. It covers public-domain concepts explained in our own words:

- **AI/** — supervised learning (A→B mapping), retrieval-augmented generation (RAG)
- **Finance/** — compound interest, diversification
- **Productivity/** — spaced repetition, the Eisenhower matrix

The tutor is corpus-agnostic. To use your own materials instead, point Meno at a directory:

```bash
export DATA_REPO=/path/to/your/notes
export CORPUS_DIRS=folderA,folderB   # subfolders to index (each becomes a "course")
python scripts/build_index.py
```

> Only index material you have the right to use. Deconstructed notes of third-party courses
> or talks are derivative works — fine for private use, but don't redistribute them.
