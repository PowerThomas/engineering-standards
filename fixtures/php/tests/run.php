<?php

declare(strict_types=1);

use Fixture\Greeting;

require __DIR__ . '/../vendor/autoload.php';

if (Greeting::for('Ada') !== 'Hello Ada') {
    throw new \RuntimeException('Unexpected greeting.');
}

try {
    Greeting::for('');
} catch (\InvalidArgumentException) {
    echo "Tests passed\n";
    exit(0);
}

throw new \RuntimeException('An empty name must fail.');
