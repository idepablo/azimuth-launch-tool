"""Copy the flattened reference snapshots into bronze (DuckDB version).

Each run replaces the tables with the latest snapshot from the API, except
that a record missing from the snapshot keeps its previous rows: paging can
miss one (see flatten_reference.py), and losing it would blank out a
rocket's maker and family.
"""
import pandas as pd

import bronze_local

# table: (staged file, id column, file listing every id in the snapshot)
CONFIGS = "staging/configurations.parquet"
TABLES = {
    "agencies": ("staging/agencies.parquet", "agency_id", "staging/agencies.parquet"),
    "launcher_configurations": (CONFIGS, "config_id", CONFIGS),
    # a configuration can have no family, so its presence is checked in the full list
    "launcher_families": ("staging/configuration_families.parquet", "config_id", CONFIGS),
}


def with_missing_kept(latest, previous, id_column, ids_in_snapshot):
    """The latest rows, plus the previous rows of any id the snapshot missed."""
    missed = previous[~previous[id_column].isin(ids_in_snapshot)]
    return pd.concat([latest, missed], ignore_index=True), missed[id_column].nunique()

if __name__ == "__main__":
    for table, (staged, id_column, full_list) in TABLES.items():
        df, kept = with_missing_kept(
            pd.read_parquet(staged).astype("string"), bronze_local.read(table), id_column,
            pd.read_parquet(full_list)[id_column])
        bronze_local.write(table, df)
        print(f"{table}: {len(df)} rows in bronze, {kept} kept from the previous snapshot")
