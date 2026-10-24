#Z1 18

dlina = float(input("Введите длину: "))
shirina = float(input("Введите ширину "))

square = dlina * shirina

print("Площадь в кв. метрах: " + str(square) + "\nв кв.футах: " + str(round(square/0.3048**2, 2)) )


# Z2 24

stroka = str("Это тестовая строка")
otvet = stroka[1::2]
otvet += stroka[::2].upper()
print(otvet + "\n" + str(stroka[::2].isdigit()))


#Z3 18

s = "Революция!"
print(s[3:6] + s[9:5:-1])

s = "Эту фразу нужно обработать при помощи срезов строки"
print(s[3:6] + s[9:5:-1])


#Z4 11

z = complex(-3, 1)

if z.imag:
    imag_z = format(z.imag, '+').replace('+', '+ ').replace('-', '- ') + 'i'
else:
    imag_z = ''

s = "" if z.imag==0 else f"{z.imag:+0.1f}i"
print(f"z = {z.real:0.1f} {s}")
print(f"z = {z.real} {imag_z}")
print("z = {} {}".format(z.real, imag_z))