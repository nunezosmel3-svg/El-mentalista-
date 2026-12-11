#comando = ["saltar"]
#comando = ["atacar", "espada"]

comando = ["mover", 10, 20]

match comando:
    case ["mover", x, y]:
        print(f"Moviendo el personaje a x={x}, y={y}")
    case ["atacar", arma]:
        print(f"Atacando con {arma}")
    case ["saltar"]:
        print("El personaje salta")