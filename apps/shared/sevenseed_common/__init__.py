"""Code shared by the Sevenseed hub and every venture backend.

store     - one call that gives a venture a database connection which survives
            redeploys (Postgres when DATABASE_URL is set, SQLite otherwise).
identity  - the signed "who is this user" headers the hub forwards to ventures,
            so one Sevenseed account works everywhere.
"""
