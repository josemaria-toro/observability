-- Gives the retention account the privileges it needs to delete the data that exceeded the
-- retention: to delete, and to read only the columns that the deletion filters by.
--
-- Run it after the migrations, with the owner of the tables, and give the role as a variable:
--   psql --dbname observability -v retention_role=observability_retention \
--        -f deploy/postgres/retention_grants.sql
--
-- It is not a migration on purpose: the migrations hold nothing that depends on the environment.
-- The account cannot insert, update or read the message, the attributes or the origin IP of a log.

GRANT USAGE ON SCHEMA public TO :"retention_role";
GRANT SELECT (id, created_at), DELETE ON TABLE logs TO :"retention_role";
GRANT SELECT (id, created_at), DELETE ON TABLE log_batches TO :"retention_role";
