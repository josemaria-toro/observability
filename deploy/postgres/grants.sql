-- Gives the execution account of the worker the only privilege it needs: to insert.
--
-- Run it after the migrations, with the owner of the tables, and give the role as a variable:
--   psql --dbname observability -v execution_role=observability_worker -f deploy/postgres/grants.sql
--
-- It is not a migration on purpose: the migrations hold nothing that depends on the environment.
-- Run it again after a migration adds a table that the worker writes to.
-- The account cannot read, update or delete anything: SELECT would also be needed by RETURNING.

GRANT USAGE ON SCHEMA public TO :"execution_role";
GRANT INSERT ON TABLE log_batches, logs TO :"execution_role";
