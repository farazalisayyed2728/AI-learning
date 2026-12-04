#include <iostream>

int sumTo(int number) {
    int total = 0;
    for (int value = 1; value <= number; ++value) {
        total += value;
    }
    return total;
}

// Correct sum function that returns the total sum of numbers from 1 to number.
int sum(int number) {
    return sumTo(number);
}

int main() {
    int number;
    std::cout << "Enter a positive integer: ";
    std::cin >> number;

    if (number < 1) {
        std::cout << "Please enter a positive integer.\n";
        return 1;
    }

    std::cout << "Sum: " << sum(number) << '\n';
    return 0;
}
