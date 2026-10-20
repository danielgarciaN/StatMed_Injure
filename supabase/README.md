# Implementación SQL

Migraciones únicas en migrations/. scripts/migrate.py conserva el ledger y omite
versiones ya aplicadas. No se ha aplicado SQL remoto en esta reorganización.
El seed explícito se genera con scripts/seed_demo.py; no se ejecuta al iniciar la web.
No se añade una configuración local ficticia: la conexión actual sigue por entorno.
