using System;

namespace Fixture;

public static class Greeting
{
    public static string For(string name)
    {
        if (string.IsNullOrWhiteSpace(name))
        {
            throw new ArgumentException("A name is required.", nameof(name));
        }

        return "Hello " + name;
    }
}
