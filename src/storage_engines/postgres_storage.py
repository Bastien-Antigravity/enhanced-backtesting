#!/usr/bin/env python
# coding:utf-8

from typing import Any, Dict, List, Optional, Union, Tuple




class PostgresStorage:
    """PostgreSQL storage manager with CRUD operations and schema management"""
    Name = "PostgresStorage"
   
    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, *, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        self.sql_conn = None
        self.schema_definitions = {}
        if not name is None: self.Name = name

    #-----------------------------------------------------------------------------------------------
    # Core connection and setup methods
    def connect(self, host: str, port: int, database: str, username: str, password: str, **kwargs: Any) -> bool:
        """Establish PostgreSQL connection
           most usefull **kwargs : 
            - connect_timeout=30                  - connection timeout in seconds
            - application_name="your_app"         - identify connection in PostgreSQL
            - sslmode="require"                   - for secure connections
            - options="-c search_path=myschema"   - set default schema"""
        try:
            #FIXME use config with DB params instead of hardcoded parameters
            host = "127.0.0.1" ; port = 5432 ; database = "maindb" ; username = "dbuser" ; password = "dbuser"
            
            from psycopg2 import connect as psycopg2Connect
            self.sql_conn = psycopg2Connect(
                host=host,
                port=port,
                dbname=database,
                user=username,
                password=password,
                **kwargs
            )
            self.logger.info("{0} : connected to PostgreSQL database : '{1}' (user={2})".format(self.Name, database, username))
            return True
            
        except ImportError:
            self.logger.critical("{0} : psycopg2 package not installed...".format(self.Name))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)
        except Exception as e:
            self.logger.critical("{0} : database connection failed (database={1}, user={2}) -> {3}".format(
                self.Name, database, username, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def create_new_table(self, table_name: str, schema: Dict[str, Any], *, 
                         postgres_schema: str = "public") -> bool:
        """High-level method to define and create table in one call"""
        # Define table schema in memory
        if not self._define_table_schema(
            table_name=table_name,
            schema=schema,
            postgres_schema=postgres_schema
        ):
            return False
    
        # Create table in database
        return self._create_table_if_not_exists(table_name=table_name)

    #-----------------------------------------------------------------------------------------------
    # Core CRUD operations in calling sequence
    def create(self, table_name: str, data: Dict[str, Any]) -> Optional[int]:
        """Create a new record with automatic table creation"""
        def create_operation():
            qualified_table = self._get_qualified_table_name(table_name=table_name)
            # pop primary key 'id' as it's an auto-incremented field
            schema_def = self.schema_definitions.get(table_name, {})
            if schema_def.get('primary_key') == 'id' and 'id' in data:
                data.pop('id')
            fields = list(data.keys())
            values = self._prepare_data_for_db(data=data)
            placeholders = ['%s'] * len(fields)
            
            sql = 'INSERT INTO {0} ({1}) VALUES ({2}) RETURNING "id"'.format(
                qualified_table,
                ', '.join(['"{0}"'.format(field) for field in fields]),
                ', '.join(placeholders)
            )
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, values)
                result = cursor.fetchone()
                self.sql_conn.commit()
                
                if result:
                    return result[0]
                return None

        try:
            return self._try_operation_with_table_create(
                table_name=table_name,
                operation=create_operation
            )
        except Exception as e:
            self.logger.error("{0} : sql Create operation failed - {1}".format(self.Name, str(e)))
            self.sql_conn.rollback()
            return None

    #-----------------------------------------------------------------------------------------------
    def read(self, table_name: str, record_id: int, *, 
             fields: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        """Read a record by ID with automatic table creation"""
        def read_operation():
            qualified_table = self._get_qualified_table_name(table_name=table_name)
            if fields:
                field_list = ', '.join(['"{0}"'.format(field) for field in fields])
            else:
                field_list = '*'
                
            sql = 'SELECT {0} FROM {1} WHERE "id" = %s'.format(field_list, qualified_table)
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, (record_id,))
                result = cursor.fetchone()
                
                if result:
                    return dict(result) if hasattr(result, '_asdict') else dict(
                        zip([desc[0] for desc in cursor.description], result))
                return None

        try:
            return self._try_operation_with_table_create(
                table_name=table_name,
                operation=read_operation
            )
        except Exception as e:
            self.logger.error("{0} : sql Read record operation failed - {1}".format(self.Name, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def update(self, table_name: str, record_id: int, 
               data: Dict[str, Any]) -> bool:
        """Update a record with automatic table creation"""
        def update_operation():
            qualified_table = self._get_qualified_table_name(table_name=table_name)

            set_clause = ', '.join(['"{0}" = %s'.format(key) for key in data.keys()])
            values = self._prepare_data_for_db(data=data) + [record_id]
            
            sql = 'UPDATE {0} SET {1} WHERE "id" = %s'.format(qualified_table, set_clause)
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, values)
                self.sql_conn.commit()
                return cursor.rowcount > 0

        try:
            return self._try_operation_with_table_create(
                table_name=table_name,
                operation=update_operation
            )
        except Exception as e:
            self.logger.error("{0} : sql Update operation failed -> {1}".format(self.Name, str(e)))
            self.sql_conn.rollback()
            return False

    #-----------------------------------------------------------------------------------------------
    def delete(self, table_name: str, record_id: int) -> bool:
        """Delete a record with automatic table creation"""
        def delete_operation():
            qualified_table = self._get_qualified_table_name(table_name=table_name)
            sql = 'DELETE FROM {0} WHERE "id" = %s'.format(qualified_table)
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, (record_id,))
                self.sql_conn.commit()
                return cursor.rowcount > 0

        try:
            return self._try_operation_with_table_create(
                table_name=table_name,
                operation=delete_operation
            )
        except Exception as e:
            self.logger.error("{0} : sql Delete operation failed -> {1}".format(self.Name, str(e)))
            self.sql_conn.rollback()
            return False

    #-----------------------------------------------------------------------------------------------
    # Query methods
    def query_select(self, table_name: str, *, 
                     fields: Optional[List[str]] = None,
                     filters: Optional[Dict[str, Any]] = None,
                     order_by: Optional[str] = None,
                     limit: Optional[int] = None, 
                     offset: Optional[int] = None,
                     schema: Optional[str] = None) -> List[Dict[str, Any]]:
        """Execute SELECT query with optional filters, ordering, and pagination"""
        def query_select_operation():
            # Use provided schema or get from table definition
            if schema:
                qualified_table = '"{0}"."{1}"'.format(schema, table_name)
            else:
                qualified_table = self._get_qualified_table_name(table_name=table_name)
                
            if fields:
                field_list = ', '.join(['"{0}"'.format(field) for field in fields])
            else:
                field_list = '*'
                
            where_clause = ""
            values = []
            
            if filters:
                where_parts = []
                for key, value in filters.items():
                    if isinstance(value, (list, tuple)):
                        placeholders = ', '.join(['%s'] * len(value))
                        where_parts.append('"{0}" IN ({1})'.format(key, placeholders))
                        values.extend(value)
                    else:
                        where_parts.append('"{0}" = %s'.format(key))
                        values.append(value)
                where_clause = "WHERE " + " AND ".join(where_parts)
            
            order_clause = 'ORDER BY "{0}"'.format(order_by) if order_by else ""
            limit_clause = "LIMIT {0}".format(limit) if limit else ""
            offset_clause = "OFFSET {0}".format(offset) if offset else ""
            
            sql_parts = [
                'SELECT {0} FROM {1}'.format(field_list, qualified_table),
                where_clause,
                order_clause,
                limit_clause,
                offset_clause
            ]
            sql = " ".join(part for part in sql_parts if part)
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, values)
                results = cursor.fetchall()
                
                return [dict(row) if hasattr(row, '_asdict') else 
                       dict(zip([desc[0] for desc in cursor.description], row)) 
                       for row in results]

        try:
            # Only use table creation logic if using table-defined schema
            if schema is None:
                return self._try_operation_with_table_create(
                    table_name=table_name,
                    operation=query_select_operation
                )
            else:
                return query_select_operation()
        except Exception as e:
            self.logger.error("{0} : sql Query select operation failed -> {1}".format(self.Name, str(e)))
            return []

    #-----------------------------------------------------------------------------------------------
    def query_execute(self, sql: str, *, params: Optional[Tuple[Any, ...]] = None,
                      auto_commit: bool = True) -> Union[List[Dict[str, Any]], int, bool]:
        """Execute raw SQL query (for INSERT, UPDATE, DELETE, or complex SELECT)"""
        try:
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql, params or ())
                
                if sql.strip().upper().startswith('SELECT'):
                    results = cursor.fetchall()
                    return [dict(row) if hasattr(row, '_asdict') else 
                           dict(zip([desc[0] for desc in cursor.description], row)) 
                           for row in results]
                else:
                    if auto_commit:
                        self.sql_conn.commit()
                    return cursor.rowcount
                    
        except Exception as e:
            self.logger.error("{0} : sql Query execute operation failed -> {1}".format(self.Name, str(e)))
            if auto_commit:
                self.sql_conn.rollback()
            raise e

    #-----------------------------------------------------------------------------------------------
    # Connection management
    def close(self) -> None:
        """Close database connection"""
        if self.sql_conn:
            self.sql_conn.close()
            self.logger.info("{0} : sql Database connection closed".format(self.Name))

    #-----------------------------------------------------------------------------------------------
    # Internal schema management methods
    def _create_table_if_not_exists(self, table_name: str) -> bool:
        """Create table based on schema definition if it doesn't exist"""
        if table_name not in self.schema_definitions:
            self.logger.error("{0} : no schema defined for table {1}".format(self.Name, table_name))
            return False
        
        try:
            schema_def = self.schema_definitions[table_name]
            postgres_schema = schema_def.get('postgres_schema', 'public')
            schema = {k: v for k, v in schema_def.items() if k != 'postgres_schema'}
            
            fields_sql = []

            # Add auto-increment ID if no primary key specified
            if 'primary_key' not in schema or not schema['primary_key']:
               fields_sql.append('"id" SERIAL PRIMARY KEY')
               schema['primary_key'] = 'id'  # Set it for future reference
            
            for field_name, field_config in schema['fields'].items():
                field_type = self._map_field_type(field_type=field_config.get('type', 'string'))
                constraints = []
                
                if field_name == schema['primary_key']:
                    constraints.append('PRIMARY KEY')
                if field_config.get('required', False):
                    constraints.append('NOT NULL')
                if field_config.get('unique', False):
                    constraints.append('UNIQUE')
                if field_config.get('default') is not None:
                    constraints.append('DEFAULT {0}'.format(field_config['default']))
                
                field_sql = '"{0}" {1}'.format(field_name, field_type)
                if constraints:
                    field_sql += " " + " ".join(constraints)
                
                fields_sql.append(field_sql)
            
            # Add indexes if defined
            indexes_sql = ""
            if 'indexes' in schema:
                for index_name, index_fields in schema['indexes'].items():
                    if isinstance(index_fields, str):
                        index_fields = [index_fields]
                    quoted_fields = ['"{0}"'.format(field) for field in index_fields]
                    indexes_sql += 'CREATE INDEX IF NOT EXISTS "{0}" ON "{1}"."{2}" ({3});\n'.format(
                        index_name, postgres_schema, table_name, ', '.join(quoted_fields)
                    )

            fields_joined = ',\n'.join(fields_sql)
            create_sql = 'CREATE TABLE IF NOT EXISTS "{0}"."{1}" (\n{2}\n);\n{3}'.format(
                postgres_schema, table_name, fields_joined, indexes_sql
            )
            
            with self.sql_conn.cursor() as cursor:
                cursor.execute(create_sql)
                self.sql_conn.commit()
            
            self.logger.info("{0} : table {1}.{2} created and/or checked".format(
                self.Name, postgres_schema, table_name))
            return True
        except Exception as e:
            self.logger.error("{0} : sql Table creation failed -> {1}".format(self.Name, str(e)))
            self.sql_conn.rollback()
            return False

    #-----------------------------------------------------------------------------------------------
    def _create_postgres_schema_if_not_exists(self, schema_name: str) -> bool:
        """Create PostgreSQL schema if it doesn't exist"""
        try:
            sql = 'CREATE SCHEMA IF NOT EXISTS "{0}"'.format(schema_name)
            with self.sql_conn.cursor() as cursor:
                cursor.execute(sql)
                self.sql_conn.commit()
            
            self.logger.info("{0} : PostgreSQL schema {1} created and/or checked".format(self.Name, schema_name))
            return True
        except Exception as e:
            self.logger.error("{0} : PostgreSQL schema creation failed -> {1}".format(self.Name, str(e)))
            self.sql_conn.rollback()
            return False

    #-----------------------------------------------------------------------------------------------
    def _create_table_schema(self, table_name: str) -> bool:
        """Create table schema (creates PostgreSQL schema and table if not exists)"""
        if table_name not in self.schema_definitions:
            self.logger.error("{0} : no schema defined for table {1}".format(self.Name, table_name))
            return False
        
        schema_def = self.schema_definitions[table_name]
        postgres_schema = schema_def.get('postgres_schema', 'public')
        
        # First create PostgreSQL schema if needed
        if not self._create_postgres_schema_if_not_exists(schema_name=postgres_schema):
            return False
        
        # Then create the table
        return self._create_table_if_not_exists(table_name=table_name)

    #-----------------------------------------------------------------------------------------------
    def _define_table_schema(self, table_name: str, schema: Dict[str, Any], *, 
                             postgres_schema: str = "public") -> bool:
        """Define table schema with JSON configuration (internal use)"""
        try:
            required_fields = ['fields']
            if not all(field in schema for field in required_fields):
                self.logger.error("{0} : sql Schema missing fields dictionnary in table definition".format(self.Name))
                return False

            # Store schema with postgres schema information
            schema_with_metadata = schema.copy()
            schema_with_metadata['postgres_schema'] = postgres_schema
            self.schema_definitions[table_name] = schema_with_metadata

            self.logger.info("{0} : sql Schema defined for table {1}.{2}".format(
                self.Name, postgres_schema, table_name))
            return True
        except Exception as e:
            self.logger.error("{0} : sql Schema definition failed -> {1}".format(self.Name, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    # Internal helper methods
    def _map_field_type(self, field_type: str) -> str:
        """Map JSON field types to PostgreSQL types"""
        type_mapping = {
            'string': 'TEXT',
            'integer': 'INTEGER',
            'float': 'REAL',
            'boolean': 'BOOLEAN',
            'datetime': 'TIMESTAMP',
            'date': 'DATE',
            'json': 'JSONB',
            'uuid': 'UUID'
        }
        return type_mapping.get(field_type, 'TEXT')

    #-----------------------------------------------------------------------------------------------
    def _get_table_schema(self, table_name: str) -> str:
        """Get PostgreSQL schema for a table"""
        if table_name not in self.schema_definitions:
            return "public"
        return self.schema_definitions[table_name].get('postgres_schema', 'public')

    #-----------------------------------------------------------------------------------------------
    def _get_qualified_table_name(self, table_name: str) -> str:
        """Get fully qualified table name (schema.table)"""
        schema = self._get_table_schema(table_name=table_name)
        return '"{0}"."{1}"'.format(schema, table_name)

    #-----------------------------------------------------------------------------------------------
    def _try_operation_with_table_create(self, table_name: str, operation: callable, 
                                         *args: Any, **kwargs: Any) -> Any:
        """Try operation and create table if it fails due to missing table"""
        try:
            return operation(*args, **kwargs)
        except Exception as e:
            if "does not exist" in str(e) or "relation" in str(e) and "not exist" in str(e):
                self.logger.info("{0} : table {1} not found, attempting to create it".format(self.Name, table_name))
                if self._create_table_schema(table_name=table_name):
                    return operation(*args, **kwargs)
            raise e

    #-----------------------------------------------------------------------------------------------
    def _prepare_data_for_db(self, data: Dict[str, Any]) -> List[Any]:
        """Convert Python objects to PostgreSQL-compatible formats"""
        prepared_data = []
        for value in data.values():
            if isinstance(value, (dict, list)):
                import json as json_module
                prepared_data.append(json_module.dumps(value))
            else:
                prepared_data.append(value)
        return prepared_data




#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="PostgresStorage")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="5432")
    parser.add_argument("--database", default="maindb")
    parser.add_argument("--username", default="dbuser")
    parser.add_argument("--password", default="dbuser")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()

    from toReplace import get_config_logger
    
    # Example usage with proper error handling
    try:
        import os
        config_path = os.getenv("BACKTEST_CONFIG_PATH", "config/backtest.cfg")
        config, logger = get_config_logger(config=config_path)
        
        print("{0} started".format(PostgresStorage.Name))


        # Create PostgresStorage instance
        postgres_storage = PostgresStorage(config=config, logger=logger)
        
        # Connect to database
        success = postgres_storage.connect(
            host=args.host,
            port=int(args.port),
            database=args.database,
            username=args.username,
            password=args.password,
            connect_timeout=30,
            application_name="PostgresStorage"
        )
        
        if not success:
            print("CRITICAL: Failed to connect to database")
            exit(1)
        
        # Test operations
        # ===================================================
        # 1. Define and Create Table Schema
        # ===================================================
        print("\n=== Creating Table Schema ===")
        
        users_schema = {
            "table_name": "toto",
            "fields": {
                "name": {"type": "string", "required": True},
                "email": {"type": "string", "unique": True, "required": True},
                "age": {"type": "integer"},
                "is_active": {"type": "boolean", "default": True},
                "created_at": {"type": "datetime", "default": "CURRENT_TIMESTAMP"},
                "metadata": {"type": "json"}
            },
            "indexes": {
                "idx_users_email": "email",
                "idx_users_created": "created_at",
                "idx_users_active": "is_active"
            }
        }
        
        # Create table using high-level method
        success = postgres_storage.create_new_table(
            table_name="users",
            schema=users_schema,
            postgres_schema="public"
        )
        
        if success:
            print("✓ Table 'users' created successfully")
        else:
            print("✗ Failed to create table 'users'")
            exit(1)
        
        # ===================================================
        # 2. CRUD Operations
        # ===================================================
        print("\n=== CRUD Operations ===")
        
        # CREATE - Insert new records
        print("\n--- Creating Records ---")
        user1_id = postgres_storage.create("users", {
            "name": "John Doe",
            "email": "john.doe@example.com",
            "age": 30,
            "is_active": True,
            "metadata": {"department": "engineering", "role": "developer"}
        })
        print("Created user 1 with ID: {0}".format(user1_id))
        
        user2_id = postgres_storage.create("users", {
            "name": "Jane Smith",
            "email": "jane.smith@example.com",
            "age": 25,
            "is_active": True,
            "metadata": {"department": "marketing", "role": "manager"}
        })
        print("Created user 2 with ID: {0}".format(user2_id))
        
        # READ - Read individual records
        print("\n--- Reading Records ---")
        user1 = postgres_storage.read("users", user1_id)
        print("User 1 details: {0}".format(user1))
        
        user2 = postgres_storage.read("users", user2_id, fields=["id", "name", "email"])
        print("User 2 (selected fields): {0}".format(user2))
        
        print("\n✓ All operations completed successfully!")
        
    except Exception as e:
        print("CRITICAL: Main execution failed - {0}".format(str(e)))
        exit(1)
    
    finally:
        # Close connection
        if 'postgres_storage' in locals():
            postgres_storage.close()
            print("\nDatabase connection closed.")