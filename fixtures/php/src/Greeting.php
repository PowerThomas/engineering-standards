<?php

declare(strict_types=1);

namespace Fixture;

final class Greeting
{
    public static function for(string $name): string
    {
        if ($name === '') {
            throw new \InvalidArgumentException('A name is required.');
        }

        return 'Hello ' . $name;
    }
}
