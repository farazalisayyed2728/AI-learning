#include <iostream>

int sumTo(int number) {
    int total = 0;
    for (int value = 1; value <= number; ++value) {
        total += value;
    }
    return total;
}

int main() {
    int number;
    std::cout << "Enter a positive integer: ";
    std::cin >> number;

    if (number < 1) {
        std::cout << "Please enter a positive integer.\n";
        return 1;
    }

    std::cout << "Sum: " << sumTo(number) << '\n';
    return 0;
}
