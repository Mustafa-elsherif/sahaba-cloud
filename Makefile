CFLAGS ?= -O2 -Wall -Wextra -Werror -std=c11
sahaba-sim: csrc/sim.c
	$(CC) $(CFLAGS) -o $@ $< -lm

sanitize: csrc/sim.c
	$(CC) -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Wall -Wextra -o sahaba-sim $< -lm

test: sahaba-sim
	SAHABA_SIM=$(CURDIR)/sahaba-sim pytest -q

clean:
	rm -f sahaba-sim
.PHONY: sanitize test clean
