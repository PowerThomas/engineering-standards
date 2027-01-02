using System;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[assembly: Parallelize]

namespace Fixture.Tests;

[TestClass]
public class GreetingTests
{
    [TestMethod]
    public void GreetsByName()
    {
        Assert.AreEqual("Hello Ada", Greeting.For("Ada"));
    }

    [TestMethod]
    public void RefusesAnEmptyName()
    {
        Assert.ThrowsExactly<ArgumentException>(() => Greeting.For(" "));
    }
}
