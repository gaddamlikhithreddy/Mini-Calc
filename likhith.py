running = True
# this is comment
while running:
  print("Choose an operation of your choice: ")
  print("1. Addition")
  print("2. Subtraction")
  print("3. Multiplication")
  print("4. Division")
  print("5. Exit")

  choice = int(input("Enter your choice: "))

  if choice == 5:
        print("Bye!")
        running = False

  elif choice in (1, 2, 3, 4):
        num1 = float(input("Enter first number: "))
        num2 = float(input("Enter second number: "))

        if choice == 1:
            print(f"The sum is {num1 + num2}")

        elif choice == 2:
            print(f"The difference is {num1 - num2}")

        elif choice == 3:
            print(f"The product is {num1 * num2}")

        elif choice == 4:
            if num2 != 0:
                print(f"The quotient of {num1} and {num2} is {num1 / num2}")
            else:
                print("Cannot divide by zero!")
