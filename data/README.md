# Generated local data

The public repository does not contain the original source database.

Run:

```bash
dbt build --profiles-dir .
```

to create `data/analytics.duckdb` from the synthetic CSV seeds in `seeds/`.
The generated database is ignored by Git.
