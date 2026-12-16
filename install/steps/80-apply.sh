# Generate the state layer. On a fresh install every existing migration is already
# reflected in the defaults, so they are marked done instead of run.

run "$SKULD_PATH/bin/skuld" migrate --seed
run "$SKULD_PATH/bin/skuld" apply --no-reload
