import sys
from formbricks.up import up
from formbricks.down import down
from formbricks.generate import generate
from formbricks.seed import seed

def main():
    if len(sys.argv) < 3:
        print("Usage: python main.py formbricks [up|down|generate|seed]")
        return

    service = sys.argv[1]
    command = sys.argv[2]

    if service == "formbricks":
        if command == "up":
            up()
        elif command == "down":
            down()
        elif command == "generate":
            generate()
        elif command == "seed":
            seed()
        else:
            print("Unknown command")
    else:
        print("Unknown service")

if __name__ == "__main__":
    main()
