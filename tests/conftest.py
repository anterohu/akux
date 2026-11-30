"""pytest-asetukset. test_testityypit.py ajetaan omana ohjelmanaan (python tests/test_testityypit.py), koska sen
testit tarvitsevat väliaikaisen kansion merkkijonona ja kestävät kauan; pytest ei kerää sitä."""
collect_ignore = ["test_testityypit.py"]
