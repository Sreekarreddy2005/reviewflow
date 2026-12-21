"""Example invoice calculator. Read net amount in paise and output gross paise."""
import sys


def gross(net):
    return (net * 118 + 50) // 100


if __name__ == '__main__':
    print(gross(int(sys.stdin.read())))
