\getenv app_password ENERGYFLOW_PASSWORD
CREATE ROLE energyflow_app LOGIN PASSWORD :'app_password';
GRANT CONNECT, CREATE ON DATABASE energyflow TO energyflow_app;
ALTER ROLE energyflow_app SET timezone = 'UTC';
