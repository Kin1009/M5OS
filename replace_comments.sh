#!/usr/bin/env bash

find . -type f -name "*.py" -print0 | while IFS= read -r -d '' file; do
    tmp=$(mktemp)

    awk -v file="$file" '
    BEGIN {
        state = 0
    }

    # Line of only # ----- etc.
    /^#[[:space:]]*[-=*_]{3,}[[:space:]]*$/ {
        if (state == 0) {
            top = $0
            state = 1
            next
        }
    }

    # Middle title
    state == 1 && /^#[[:space:]]*[^#].*$/ {
        title = $0
        sub(/^#[[:space:]]*/, "", title)
        next
    }

    # Bottom line
    state == 1 && /^#[[:space:]]*[-=*_]{3,}[[:space:]]*$/ {
        pretty = title
        pretty = tolower(pretty)
        pretty = toupper(substr(pretty,1,1)) substr(pretty,2)

        printf "\n%s\n", file
        print "Replace:"
        print "  " top
        print "  # " title
        print "  " $0
        print "With:"
        print "  # " pretty

        printf "Accept? (y/N): "
        fflush()

        getline ans < "/dev/tty"

        if (ans ~ /^[Yy]$/)
            print "# " pretty
        else {
            print top
            print "# " title
            print $0
        }

        state = 0
        next
    }

    {
        if (state == 1) {
            print top
            print "# " title
            state = 0
        }
        print
    }
    ' "$file" > "$tmp"

    mv "$tmp" "$file"
done